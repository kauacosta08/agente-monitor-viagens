"""Segunda fonte de cruzeiros: 123 Cruzeiros (uma página por saída, com data e preço em USD).

Respeita o robots.txt do site: não usa a busca (/search?), só as páginas de cada saída (/f-...)
listadas no sitemap público. Cada saída nova é lida uma única vez; depois só são relidas as que
caem na sua janela de datas. As páginas pesam cerca de 1 MB, então o volume é controlado.
"""

import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests

from config import (
    JANELA_CRUZEIRO,
    LINHAS_CRUZEIRO,
    LOTE_NOVAS_123,
    NOITES_CRUZEIRO,
    PORTOS_CRUZEIRO,
    SITEMAP_123,
    TENTATIVAS_123,
    TOLERANCIA_DIAS_CRUZEIRO,
)
from cruzeiros import ErroCruzeiros, datas_na_janela

CABECALHOS = {
    "User-Agent": "agente-monitor-viagens (projeto pessoal; leitura de poucas paginas por dia)",
    "Accept-Language": "pt-BR,pt;q=0.9",
}
RE_URL_SAIDA = re.compile(r"/f-\d+-(msc|royal-caribbean|norwegian-cruise-line)-[^/?#]*caribe/?$")
RE_TITULO = re.compile(r"<title>(.*?)</title>", re.DOTALL)
RE_PORTO_TITULO = re.compile(r"sa[ií]da de (.+?), em ")
RE_PRECO_TITULO = re.compile(r"a partir de US\$\s*([\d\.,]+)")
RE_NAVIO_TITULO = re.compile(r"a bordo d[oa]s?\s+(.+?)\s*$")
RE_SAIDA = re.compile(r"(\d{2})/(\d{2})/(\d{4}) (\d+) d / (\d+) n Cabine (.+?) Outras partidas")

LINHA_POR_SLUG = {"msc": "msc-cruises", "royal-caribbean": "royal-caribbean-international",
                  "norwegian-cruise-line": "norwegian-cruise-line"}

def _baixar(url: str) -> str:
    try:
        resposta = requests.get(url, headers=CABECALHOS, timeout=60)
        resposta.raise_for_status()
        return resposta.text
    except requests.RequestException as erro:
        raise ErroCruzeiros(f"Falha ao baixar {url}: {erro}") from erro


def listar_saidas() -> list[str]:
    """URLs das saídas de MSC, Royal Caribbean e NCL no Caribe, pelo sitemap público."""
    urls = re.findall(r"<loc>([^<]+)</loc>", _baixar(SITEMAP_123))
    # "yacht-club" são suítes premium da MSC, fora do que você procura.
    return [u for u in urls if RE_URL_SAIDA.search(u) and "yacht-club" not in u]


def linha_da_url(url: str) -> str | None:
    m = RE_URL_SAIDA.search(url)
    return LINHAS_CRUZEIRO.get(LINHA_POR_SLUG[m.group(1)]) if m else None


def normalizar_porto(texto: str) -> str | None:
    """Reduz o nome do porto aos três de interesse (ou None)."""
    minusculo = texto.lower()
    for chave, nome in (("miami", "Miami"), ("canaveral", "Port Canaveral"), ("lauderdale", "Fort Lauderdale")):
        if chave in minusculo:
            return nome
    return None


def numero_usd(texto: str) -> float:
    """'1.234' ou '1.234,50' (formato brasileiro) para float."""
    return float(texto.replace(".", "").replace(",", "."))


def extrair_saida(html: str) -> dict | None:
    """Extrai os dados da saída de uma página. Devolve None se o layout não for o esperado."""
    titulo_m = RE_TITULO.search(html)
    if not titulo_m:
        return None
    titulo = re.sub(r"\s+", " ", titulo_m.group(1)).strip()
    texto = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.DOTALL)
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"\s+", " ", texto)

    saida = RE_SAIDA.search(texto)
    preco = RE_PRECO_TITULO.search(titulo)
    porto = RE_PORTO_TITULO.search(titulo)
    navio = RE_NAVIO_TITULO.search(titulo)
    if not (saida and preco and porto and navio):
        return None

    dia, mes, ano, _dias, noites, cabine = saida.groups()
    return {
        "data": f"{ano}-{mes}-{dia}",
        "noites": int(noites),
        "cabine": cabine.strip().lower(),
        "porto_original": porto.group(1).strip(),
        "porto": normalizar_porto(porto.group(1)),
        "navio": navio.group(1).strip(),
        "preco_usd": numero_usd(preco.group(1)),
    }


def e_relevante(saida: dict) -> bool:
    """A saída interessa: 6 a 7 noites, um dos três portos e data dentro da janela (com tolerância)."""
    return (
        saida["noites"] in NOITES_CRUZEIRO
        and saida["porto"] in PORTOS_CRUZEIRO.values()
        and bool(datas_na_janela([saida["data"]]))
    )


OK, INDISPONIVEL, FALHA, IRRELEVANTE = "ok", "indisponivel", "falha", "irrelevante"


def classificar(html: str) -> tuple[str, dict | None]:
    """Lê uma página e diz o que ela é.

    - OK: saída lida com sucesso.
    - INDISPONIVEL: o site mostra uma página genérica (a saída deixou de existir). Não adianta reler.
    - FALHA: parece uma saída, mas o layout não bate (o site pode ter mudado). Merece nova tentativa.
    """
    dados = extrair_saida(html)
    if dados:
        return OK, dados
    titulo = RE_TITULO.search(html)
    texto_titulo = titulo.group(1) if titulo else ""
    if "a partir de" in texto_titulo:
        porto = RE_PORTO_TITULO.search(re.sub(r"\s+", " ", texto_titulo))
        if porto and normalizar_porto(porto.group(1)) is None:
            # Sai de um porto que não é Miami/Canaveral/Lauderdale: não interessa, mesmo que o layout
            # seja diferente. Não vale insistir nem contar como falha.
            return IRRELEVANTE, None
        return FALHA, None
    return INDISPONIVEL, None


def _ler(url: str) -> tuple[str, dict | None]:
    try:
        time.sleep(0.3)  # pausa curta entre leituras, para não sobrecarregar o site
        return classificar(_baixar(url))
    except ErroCruzeiros:
        return FALHA, None


def coletar(cache: dict, lote_novas: int = LOTE_NOVAS_123, hoje: date | None = None) -> dict:
    """Atualiza o cache de saídas e devolve o resumo.

    - Saídas desconhecidas: lê até `lote_novas` por execução (uma vez só cada).
    - Saídas conhecidas e relevantes: relê todas, para acompanhar o preço.
    - Saídas conhecidas e fora da janela: nunca mais são lidas.
    Devolve {"ofertas": [(url, dados)], "lidas": n, "novas_lidas": n, "faltam": n, "falhas": n,
    "indisponiveis": n, "total": n}.
    """
    hoje = hoje or date.today()
    urls = listar_saidas()
    conjunto = set(urls)

    novas = [u for u in urls if u not in cache][:lote_novas]
    relidas = [u for u in urls if cache.get(u, {}).get("relevante")]
    alvo = novas + relidas

    with ThreadPoolExecutor(max_workers=3) as pool:
        leituras = list(pool.map(_ler, alvo))

    falhas = indisponiveis = 0
    for url, (status, dados) in zip(alvo, leituras):
        entrada = cache.setdefault(url, {"tentativas": 0})
        if status == INDISPONIVEL:
            indisponiveis += 1
            entrada["relevante"] = False  # a saída deixou de existir: nunca mais é lida
            entrada["indisponivel"] = True
            continue
        if status == IRRELEVANTE:
            entrada["relevante"] = False  # porto fora da lista: nunca mais é lida
            continue
        if status == FALHA:
            falhas += 1
            entrada["tentativas"] = entrada.get("tentativas", 0) + 1
            if entrada["tentativas"] >= TENTATIVAS_123 and "relevante" not in entrada:
                entrada["relevante"] = False  # página que nunca lê direito: abandonada
            continue
        entrada.update(dados)
        entrada["tentativas"] = 0
        entrada["relevante"] = e_relevante(dados)
        entrada["lida_em"] = hoje.isoformat()

    ofertas = [
        (u, cache[u]) for u in urls if cache.get(u, {}).get("relevante") and cache[u].get("preco_usd")
    ]
    return {
        "ofertas": ofertas,
        "lidas": len(alvo),
        "novas_lidas": len(novas),
        "faltam": sum(1 for u in conjunto if u not in cache or "relevante" not in cache[u]),
        "falhas": falhas,
        "indisponiveis": indisponiveis,
        "total": len(urls),
    }


def normalizar_navio(nome: str) -> str:
    return re.sub(r"[^a-z0-9]", "", nome.lower())


def mesmo_navio(a: str, b: str) -> bool:
    na, nb = normalizar_navio(a), normalizar_navio(b)
    return bool(na) and bool(nb) and (na in nb or nb in na)
