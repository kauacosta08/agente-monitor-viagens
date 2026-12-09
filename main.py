"""Agente Monitor de Viagens: consulta voos, compara com metas e histórico e avisa por e-mail.

Uso:
    python main.py            # execução normal (grava o histórico e envia e-mail se houver alerta)
    python main.py --dry-run  # só mostra o que faria: não grava histórico nem envia e-mail
"""

import argparse
import os
import sys
from datetime import datetime, timedelta

from dotenv import load_dotenv

import historico
import notificacao
import regras
import voos
from config import CONSULTAS_SERPAPI_POR_EXECUCAO, PASTA


def escolher_combinacoes(estado: dict, prioritarias: list, quantidade: int):
    """Monta a fila de consultas: primeiro as do termômetro, depois o rodízio."""
    agora = datetime.now()
    fila = []

    for combinacao in prioritarias:
        if len(fila) >= max(quantidade - 1, 0):  # sempre sobra 1 busca para o rodízio
            break
        registro = estado["voos"].get("|".join(combinacao))
        recente = (
            registro
            and registro["ultima_consulta"]
            and datetime.fromisoformat(registro["ultima_consulta"]) > agora - timedelta(days=2)
        )
        if not recente:
            fila.append((combinacao, "termometro"))

    todas = voos.todas_as_combinacoes()
    cursor = estado["cursor"] % len(todas)
    while len(fila) < quantidade:
        fila.append((todas[cursor], "rodizio"))
        cursor = (cursor + 1) % len(todas)
    return fila, cursor


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="não grava histórico nem envia e-mail")
    args = parser.parse_args()

    load_dotenv(PASTA / ".env")
    chave_serpapi = os.getenv("SERPAPI_API_KEY")
    token_travelpayouts = os.getenv("TRAVELPAYOUTS_API_KEY")
    if not chave_serpapi:
        print("Falta SERPAPI_API_KEY (arquivo .env ou Secrets do GitHub).")
        return 1

    estado = historico.carregar()

    prioritarias = voos.termometro(token_travelpayouts) if token_travelpayouts else []
    print(f"Termômetro (GRU): {len(prioritarias)} tarifa(s) barata(s) na janela de datas.")

    fila, novo_cursor = escolher_combinacoes(estado, prioritarias, CONSULTAS_SERPAPI_POR_EXECUCAO)

    alertas, erros = [], []
    for (destino, ida, volta), origem_busca in fila:
        print(f"Consultando {destino} | ida {ida} | volta {volta} ({origem_busca})")
        try:
            resultado = voos.buscar_serpapi(chave_serpapi, destino, ida, volta)
        except voos.ErroApi as erro:
            print(f"  ERRO: {erro}")
            erros.append(str(erro))
            continue

        registro = historico.entrada(estado, destino, ida, volta)
        av = regras.avaliar(registro, resultado)
        print(f"  {len(resultado)} voo(s); melhor das companhias de interesse: "
              f"{av.melhor_voo['preco'] if av.melhor_voo else '-'}; "
              f"menor geral: {av.voo_geral['preco'] if av.voo_geral else '-'}; "
              f"motivos: {av.motivos or '-'}")

        if av.motivos:
            alertas.append(
                {
                    "destino": destino,
                    "ida": ida,
                    "volta": volta,
                    "melhor": av.melhor_voo,
                    "geral": av.voo_geral,
                    "media_anterior": av.media_anterior,
                    "motivos": av.motivos,
                    "origem_busca": origem_busca,
                }
            )

    estado["cursor"] = novo_cursor

    if alertas:
        alertas.sort(key=lambda a: (a["melhor"] is None, a["melhor"]["preco"] if a["melhor"] else 0))
        assunto = notificacao.montar_assunto(alertas)
        corpo = notificacao.formatar_alertas(alertas)
        print("\n" + assunto + "\n" + corpo)
        if not args.dry_run:
            notificacao.enviar_email(assunto, corpo, notificacao.formatar_alertas_html(alertas))
            print("E-mail de alertas enviado.")
    else:
        print("Nenhum alerta nesta execução.")

    todas_falharam = bool(fila) and len(erros) == len(fila)
    if todas_falharam and not args.dry_run:
        try:
            notificacao.enviar_email(
                "⚠️ Monitor de Viagens: todas as consultas falharam",
                "Nenhuma consulta funcionou nesta execução.\n\n" + "\n".join(sorted(set(erros))),
            )
        except Exception as erro:  # não esconder o erro original
            print(f"Também não foi possível enviar o e-mail de erro: {erro}")

    if args.dry_run:
        print("(dry-run: histórico não gravado)")
    else:
        historico.salvar(estado)

    return 1 if todas_falharam else 0


if __name__ == "__main__":
    sys.exit(main())
