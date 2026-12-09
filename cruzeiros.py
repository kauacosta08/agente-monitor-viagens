"""Coleta de cruzeiros: lê os roteiros da revendedora The Cruise Web e converte o preço para BRL.

A leitura é direta (regex sobre o texto da página). O Gemini só entra como plano B,
quando o layout muda e o preço não é encontrado pelo método direto.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import requests

from config import (
    GEMINI_MODELO,
    JANELA_CRUZEIRO,
    LINHAS_CRUZEIRO,
    NOITES_CRUZEIRO,
    PORTOS_CRUZEIRO,
    SITEMAP_CRUZEIROS,
    TOLERANCIA_DIAS_CRUZEIRO,
)

CABECALHOS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
}
RE_ROTEIRO = re.compile(r"/cruise-lines/([^/]+)/ship-([^/]+)/(\d+)-nights?-")
RE_PRECO = re.compile(r"from\s*\$\s*([\d,]+(?:\.\d+)?)\s*per person", re.IGNORECASE)
RE_DATAS = re.compile(r'departureDates\\*"\s*:\s*\[(.*?)\]', re.DOTALL)
RE_DATA_ISO = re.compile(r"(\d{4}-\d{2}-\d{2})T")


class ErroCruzeiros(Exception):
    """Falha ao coletar dados de cruzeiros (rede, sitemap, câmbio...)."""


def _baixar(url: str) -> str:
    try:
        resposta = requests.get(url, headers=CABECALHOS, timeout=60)
        resposta.raise_for_status()
        return resposta.text
    except requests.RequestException as erro:
        raise ErroCruzeiros(f"Falha ao baixar {url}: {erro}") from erro


def _json(url: str) -> dict:
    resposta = requests.get(url, timeout=30)
    resposta.raise_for_status()
    return resposta.json()


def _cambio_awesomeapi() -> float:
    return float(_json("https://economia.awesomeapi.com.br/json/last/USD-BRL")["USDBRL"]["bid"])


def _cambio_frankfurter() -> float:
    return float(_json("https://api.frankfurter.dev/v1/latest?base=USD&symbols=BRL")["rates"]["BRL"])


def _cambio_open_er() -> float:
    return float(_json("https://open.er-api.com/v6/latest/USD")["rates"]["BRL"])


# Várias fontes gratuitas, porque os servidores do GitHub compartilham endereço e às vezes
# tomam "429 Too Many Requests" de uma delas.
FONTES_CAMBIO = (
    ("AwesomeAPI", _cambio_awesomeapi),
    ("Frankfurter", _cambio_frankfurter),
    ("ExchangeRate-API", _cambio_open_er),
)
IDADE_MAXIMA_COTACAO_SALVA = 7  # dias


def obter_cambio_usd_brl(salvo: dict | None = None) -> tuple[float, str]:
    """Cotação do dólar em reais. Devolve (valor, fonte).

    Tenta as fontes em ordem; se todas falharem, usa a última cotação salva (até 7 dias).
    """
    falhas = []
    for nome, funcao in FONTES_CAMBIO:
        try:
            valor = funcao()
            if valor > 0:
                return valor, nome
            falhas.append(f"{nome}: valor inválido")
        except (requests.RequestException, KeyError, ValueError, TypeError) as erro:
            falhas.append(f"{nome}: {erro}")

    if salvo and salvo.get("valor") and salvo.get("data"):
        idade = (date.today() - date.fromisoformat(salvo["data"])).days
        if idade <= IDADE_MAXIMA_COTACAO_SALVA:
            return float(salvo["valor"]), f"última cotação salva ({salvo['data']})"
    raise ErroCruzeiros("Falha ao obter o câmbio em todas as fontes: " + " | ".join(falhas))


def interessa(url: str) -> dict | None:
    """Se a URL é um roteiro de interesse, devolve linha, navio, noites e porto; senão None."""
    m = RE_ROTEIRO.search(url)
    if not m:
        return None
    linha_slug, navio_slug, noites = m.group(1), m.group(2), int(m.group(3))
    porto_slug = next((p for p in PORTOS_CRUZEIRO if p in url), None)
    if linha_slug not in LINHAS_CRUZEIRO or noites not in NOITES_CRUZEIRO or not porto_slug:
        return None
    return {
        "linha": LINHAS_CRUZEIRO[linha_slug],
        "navio": navio_slug.replace("-", " ").title(),
        "noites": noites,
        "porto": PORTOS_CRUZEIRO[porto_slug],
    }


def listar_roteiros() -> dict[str, dict]:
    """Lê o sitemap e devolve {url: dados} dos roteiros de interesse."""
    indice = re.findall(r"<loc>([^<]+)</loc>", _baixar(SITEMAP_CRUZEIROS))
    with ThreadPoolExecutor(max_workers=6) as pool:
        paginas = list(pool.map(lambda u: re.findall(r"<loc>([^<]+)</loc>", _baixar(u)), indice))
    roteiros = {}
    for lista in paginas:
        for url in lista:
            dados = interessa(url)
            if dados:
                roteiros[url] = dados
    return roteiros


def _texto_limpo(html: str) -> str:
    texto = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.DOTALL)
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", texto)


def extrair_com_gemini(texto: str, chave: str) -> float | None:
    """Plano B: pede ao Gemini o menor preço por pessoa (USD) a partir do texto da página."""
    prompt = (
        "O texto abaixo é de uma página de roteiro de cruzeiro. Extraia o menor preço publicado por "
        "pessoa, em dólares americanos (número, sem símbolo). Se não houver preço, devolva null.\n\n"
        + texto[:6000]
    )
    corpo = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "OBJECT",
                "properties": {"preco_usd_por_pessoa": {"type": "NUMBER", "nullable": True}},
            },
        },
    }
    try:
        resposta = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODELO}:generateContent",
            headers={"x-goog-api-key": chave},
            json=corpo,
            timeout=60,
        )
        if resposta.status_code != 200:
            print(f"  AVISO: Gemini respondeu HTTP {resposta.status_code}: {resposta.text[:200]}")
            return None
        texto_json = resposta.json()["candidates"][0]["content"]["parts"][0]["text"]
        valor = json.loads(texto_json).get("preco_usd_por_pessoa")
        return float(valor) if valor else None
    except (requests.RequestException, KeyError, IndexError, ValueError) as erro:
        print(f"  AVISO: falha ao usar o Gemini: {erro}")
        return None


def extrair_pagina(html: str, chave_gemini: str | None = None) -> dict:
    """Extrai preço USD "a partir de" e datas de saída de uma página de roteiro."""
    texto = _texto_limpo(html)
    m = RE_PRECO.search(texto)
    preco = float(m.group(1).replace(",", "")) if m else None
    usou_gemini = False
    if preco is None and chave_gemini:
        preco = extrair_com_gemini(texto, chave_gemini)
        usou_gemini = preco is not None

    datas = []
    bloco = RE_DATAS.search(html)
    if bloco:
        datas = sorted(set(RE_DATA_ISO.findall(bloco.group(1))))
    return {"preco_usd": preco, "datas": datas, "usou_gemini": usou_gemini}


def datas_na_janela(datas: list[str]) -> list[str]:
    inicio = date.fromisoformat(JANELA_CRUZEIRO[0]) - timedelta(days=TOLERANCIA_DIAS_CRUZEIRO)
    fim = date.fromisoformat(JANELA_CRUZEIRO[1]) + timedelta(days=TOLERANCIA_DIAS_CRUZEIRO)
    return [d for d in datas if inicio <= date.fromisoformat(d) <= fim]


def consultar_roteiro(url: str, chave_gemini: str | None = None) -> dict:
    """Baixa e extrai um roteiro. Em caso de falha, devolve {"erro": mensagem}."""
    try:
        resultado = extrair_pagina(_baixar(url), chave_gemini)
    except ErroCruzeiros as erro:
        return {"erro": str(erro)}
    resultado["datas_janela"] = datas_na_janela(resultado["datas"])
    return resultado


def consultar_roteiros(urls: list[str], chave_gemini: str | None = None) -> dict[str, dict]:
    """Consulta vários roteiros em paralelo (poucas conexões, para não sobrecarregar o site)."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        resultados = list(pool.map(lambda u: consultar_roteiro(u, chave_gemini), urls))
    return dict(zip(urls, resultados))
