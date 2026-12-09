"""Teste da Fase 3: consulta preços de voos no Travelpayouts (Aviasales Data API)."""

import os
import sys

import requests
from dotenv import load_dotenv

URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"
ORIGEM = "FLN"
DESTINOS = ["MIA", "MCO", "FLL", "TPA"]
MESES = ["2027-11", "2027-12"]


def buscar(token: str, destino: str, mes: str) -> dict:
    parametros = {
        "origin": ORIGEM,
        "destination": destino,
        "departure_at": mes,
        "one_way": "false",
        "currency": "brl",
        "sorting": "price",
        "limit": 5,
        "token": token,
    }
    resposta = requests.get(URL, params=parametros, timeout=30)
    print(f"  HTTP {resposta.status_code}")
    resposta.raise_for_status()
    return resposta.json()


def main() -> int:
    load_dotenv()
    token = os.getenv("TRAVELPAYOUTS_API_KEY")
    if not token:
        print("Falta TRAVELPAYOUTS_API_KEY no arquivo .env")
        return 1

    for destino in DESTINOS:
        for mes in MESES:
            print(f"{ORIGEM} -> {destino} | ida em {mes}")
            try:
                dados = buscar(token, destino, mes)
            except requests.RequestException as erro:
                print(f"  Erro: {erro}")
                continue

            if not dados.get("success"):
                print(f"  Resposta sem sucesso: {dados}")
                continue

            ofertas = dados.get("data", [])
            print(f"  Moeda: {dados.get('currency')} | ofertas: {len(ofertas)}")
            for oferta in ofertas:
                print(
                    f"   - {oferta.get('price')} | {oferta.get('airline')} | "
                    f"ida {oferta.get('departure_at', '')[:10]} | "
                    f"volta {oferta.get('return_at', '')[:10]} | "
                    f"conexões ida: {oferta.get('transfers')}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
