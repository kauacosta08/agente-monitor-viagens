"""Teste da Fase 3: consulta voos de FLN no SerpApi (Google Flights).

Faz poucas buscas, porque o plano gratuito tem 250 por mês.
"""

import os
import sys

import requests
from dotenv import load_dotenv

URL = "https://serpapi.com/search.json"

# (destino, ida, volta, descrição)
BUSCAS = [
    ("MCO", "2027-11-20", "2027-12-08", "datas-alvo (viagem de ~18 dias)"),
    ("MCO", "2027-07-10", "2027-07-28", "controle (datas mais próximas, só para validar a chave)"),
]


def buscar(chave: str, destino: str, ida: str, volta: str) -> dict:
    parametros = {
        "engine": "google_flights",
        "departure_id": "FLN",
        "arrival_id": destino,
        "outbound_date": ida,
        "return_date": volta,
        "type": "1",  # ida e volta
        "adults": "1",  # preço por pessoa
        "currency": "BRL",
        "hl": "pt-br",
        "gl": "br",
        "api_key": chave,
    }
    resposta = requests.get(URL, params=parametros, timeout=60)
    print(f"  HTTP {resposta.status_code}")
    try:
        return resposta.json()
    except ValueError:
        return {"error": resposta.text[:200]}


def main() -> int:
    load_dotenv()
    chave = os.getenv("SERPAPI_API_KEY")
    if not chave:
        print("Falta SERPAPI_API_KEY no arquivo .env")
        return 1

    for destino, ida, volta, descricao in BUSCAS:
        print(f"FLN -> {destino} | {ida} a {volta} | {descricao}")
        dados = buscar(chave, destino, ida, volta)

        if dados.get("error"):
            print(f"  Aviso da API: {dados['error']}")
            continue

        voos = dados.get("best_flights", []) + dados.get("other_flights", [])
        print(f"  Voos encontrados: {len(voos)}")
        for voo in voos[:5]:
            trechos = voo.get("flights", [])
            companhias = sorted({t.get("airline", "?") for t in trechos})
            escalas = max(len(trechos) - 1, 0)
            print(f"   - R$ {voo.get('price')} | {', '.join(companhias)} | escalas na ida: {escalas}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
