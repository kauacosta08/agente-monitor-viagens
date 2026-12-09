"""Teste ponta a ponta do e-mail: 3 preços reais (datas já à venda) + 1 exemplo simulado.

Não grava histórico. Gasta 3 buscas do SerpApi.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # acha os módulos da raiz

from dotenv import load_dotenv  # noqa: E402

import notificacao  # noqa: E402
import regras
import voos
from config import PASTA
from regras import ABAIXO_DO_TETO, QUEDA_15

IDA, VOLTA = "2027-07-10", "2027-07-28"  # datas já disponíveis no Google Flights
DESTINOS_TESTE = ["MCO", "MIA", "FLL"]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(PASTA / ".env")
    chave = os.getenv("SERPAPI_API_KEY")
    if not chave:
        print("Falta SERPAPI_API_KEY no .env")
        return 1

    itens = []
    for destino in DESTINOS_TESTE:
        print(f"Buscando FLN -> {destino} | {IDA} a {VOLTA}")
        resultado = voos.buscar_serpapi(chave, destino, IDA, VOLTA)
        if not resultado:
            print("  sem resultados")
            continue
        av = regras.avaliar(regras.nova_entrada(), resultado)  # entrada nova: não toca o histórico
        print(f"  {len(resultado)} voos; interesse: {av.melhor_voo and av.melhor_voo['preco']}; "
              f"geral: {av.voo_geral['preco']}")
        itens.append(
            {
                "destino": destino,
                "ida": IDA,
                "volta": VOLTA,
                "melhor": av.melhor_voo,
                "geral": av.voo_geral,
                "media_anterior": None,
                "motivos": [],  # preços reais, mas sem meta atingida: nenhum selo
                "origem_busca": "teste",
            }
        )

    # Exemplo SIMULADO só para mostrar o visual de um alerta de verdade (preços fictícios).
    itens.append(
        {
            "destino": "MCO",
            "ida": "2027-11-20",
            "volta": "2027-12-08",
            "melhor": {"preco": 3890, "companhias": ["LATAM", "American"], "escalas": 1},
            "geral": {"preco": 3890, "companhias": ["LATAM", "American"], "escalas": 1},
            "media_anterior": 4700,
            "motivos": [ABAIXO_DO_TETO, QUEDA_15],
            "origem_busca": "teste",
            "simulado": True,
        }
    )

    if len(itens) < 2:
        print("Poucos preços reais encontrados, e-mail não enviado.")
        return 1

    aviso = (
        "E-MAIL DE TESTE. Os 3 primeiros cartões têm preços reais de julho/2027 (sem selos, pois nenhuma "
        "meta foi atingida). O último cartão é um EXEMPLO SIMULADO, com preços fictícios, para mostrar "
        "como será um alerta de oferta de verdade."
    )
    texto = aviso + "\n\n" + notificacao.formatar_alertas(itens)
    html = notificacao.formatar_alertas_html(itens, aviso_topo=aviso)
    notificacao.enviar_email("[TESTE] 🔥 OFERTA DE VOO: novo visual do alerta", texto, html)
    print("E-mail de teste enviado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
