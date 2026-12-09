"""Coleta de voos: busca principal no SerpApi (Google Flights) e termômetro no Travelpayouts."""

from datetime import date, timedelta

import requests

from config import (
    CODIGOS_COMPANHIAS,
    DATAS_IDA,
    DESTINOS,
    DURACAO_DIAS,
    DURACAO_MAX_DIAS,
    DURACAO_MIN_DIAS,
    JANELA_IDA,
    MESES_TERMOMETRO,
    ORIGEM,
    ORIGEM_TERMOMETRO,
    TETO_TERMOMETRO_BRL,
)

SERPAPI_URL = "https://serpapi.com/search.json"
TRAVELPAYOUTS_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
SEM_RESULTADOS = "hasn't returned any results"


class ErroApi(Exception):
    """Falha ao consultar uma API (chave inválida, limite estourado, rede...)."""


def data_volta(ida: str) -> str:
    return (date.fromisoformat(ida) + timedelta(days=DURACAO_DIAS)).isoformat()


def todas_as_combinacoes() -> list[tuple[str, str, str]]:
    """Todas as combinações (destino, ida, volta) do rodízio, em ordem fixa."""
    return [(destino, ida, data_volta(ida)) for ida in DATAS_IDA for destino in DESTINOS]


def buscar_serpapi(chave: str, destino: str, ida: str, volta: str) -> list[dict]:
    """Busca voos ida e volta de ORIGEM para destino. Lista vazia = sem tarifas à venda."""
    parametros = {
        "engine": "google_flights",
        "departure_id": ORIGEM,
        "arrival_id": destino,
        "outbound_date": ida,
        "return_date": volta,
        "type": "1",  # ida e volta
        "adults": "1",  # o preço vem por pessoa
        "currency": "BRL",
        "hl": "pt-br",
        "gl": "br",
        "api_key": chave,
    }
    try:
        resposta = requests.get(SERPAPI_URL, params=parametros, timeout=60)
        dados = resposta.json()
    except (requests.RequestException, ValueError) as erro:
        raise ErroApi(f"Falha ao consultar o SerpApi: {erro}") from erro

    erro_api = dados.get("error")
    if erro_api:
        if SEM_RESULTADOS in erro_api:
            return []
        raise ErroApi(f"SerpApi: {erro_api}")
    if resposta.status_code != 200:
        raise ErroApi(f"SerpApi: HTTP {resposta.status_code}")

    voos = []
    for voo in dados.get("best_flights", []) + dados.get("other_flights", []):
        preco = voo.get("price")
        if preco is None:
            continue
        trechos = voo.get("flights", [])
        voos.append(
            {
                "preco": preco,
                "companhias": sorted({t.get("airline", "?") for t in trechos}),
                "escalas": max(len(trechos) - 1, 0),
            }
        )
    return voos


def termometro(token: str) -> list[tuple[str, str, str]]:
    """Procura tarifas baratas saindo de GRU (Travelpayouts) dentro da janela de datas.

    Devolve combinações (destino, ida, volta) que valem uma consulta no SerpApi.
    Falhas aqui não derrubam o agente: o termômetro é só um bônus.
    """
    inicio, fim = (date.fromisoformat(d) for d in JANELA_IDA)
    achados = {}
    for destino in DESTINOS:
        for mes in MESES_TERMOMETRO:
            parametros = {
                "origin": ORIGEM_TERMOMETRO,
                "destination": destino,
                "departure_at": mes,
                "one_way": "false",
                "currency": "brl",
                "sorting": "price",
                "limit": 20,
                "token": token,
            }
            try:
                resposta = requests.get(TRAVELPAYOUTS_URL, params=parametros, timeout=30)
                resposta.raise_for_status()
                ofertas = resposta.json().get("data", [])
            except (requests.RequestException, ValueError) as erro:
                print(f"  Termômetro: falha em {destino} {mes}: {erro}")
                continue

            for oferta in ofertas:
                ida_txt = (oferta.get("departure_at") or "")[:10]
                volta_txt = (oferta.get("return_at") or "")[:10]
                if not ida_txt or not volta_txt:
                    continue
                ida, volta = date.fromisoformat(ida_txt), date.fromisoformat(volta_txt)
                duracao = (volta - ida).days
                if (
                    inicio <= ida <= fim
                    and DURACAO_MIN_DIAS <= duracao <= DURACAO_MAX_DIAS
                    and oferta.get("price", 10**9) <= TETO_TERMOMETRO_BRL
                    and oferta.get("airline") in CODIGOS_COMPANHIAS
                ):
                    achados[(destino, ida_txt, volta_txt)] = oferta["price"]
    return sorted(achados, key=achados.get)
