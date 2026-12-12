"""Agente Monitor de Viagens: consulta voos e cruzeiros, compara com metas e histórico e avisa por e-mail.

Uso:
    python main.py                  # execução normal (grava o histórico e envia e-mail se houver alerta)
    python main.py --dry-run        # só mostra o que faria: não grava histórico nem envia e-mail
    python main.py --dry-run --sem-voos   # testa só os cruzeiros, sem gastar buscas do SerpApi
    python main.py --dry-run --sem-voos --resumo-agora   # mostra o resumo semanal sem enviar
O resumo semanal é enviado sozinho aos domingos (horário de Brasília).
"""

import argparse
import os
import sys
from datetime import date, datetime, timedelta

from dotenv import load_dotenv

import cruzeiros
import cruzeiros123
import historico
import notificacao
import regras
import resumo
import voos
from config import CONSULTAS_SERPAPI_POR_EXECUCAO, DIAS_IGNORAR_ROTEIRO, PASTA


# --- Voos -----------------------------------------------------------------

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


def processar_voos(estado: dict, chave_serpapi: str, token_travelpayouts: str | None):
    """Devolve (alertas, erros, total_de_consultas)."""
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
    alertas.sort(key=lambda a: (a["melhor"] is None, a["melhor"]["preco"] if a["melhor"] else 0))
    return alertas, erros, len(fila)


# --- Cruzeiros --------------------------------------------------------------

def _ignorado(registro: dict | None, hoje: date) -> bool:
    return bool(
        registro and registro.get("ignorar_ate") and date.fromisoformat(registro["ignorar_ate"]) > hoje
    )


def processar_cruzeiros(estado: dict, chave_gemini: str | None):
    """Devolve a lista de alertas de cruzeiro. Lança ErroCruzeiros se nada puder ser coletado."""
    hoje = date.today()
    cambio, fonte_cambio = cruzeiros.obter_cambio_usd_brl(estado.get("cambio"))
    if not fonte_cambio.startswith("última"):
        estado["cambio"] = {"valor": cambio, "data": hoje.isoformat()}
    roteiros = cruzeiros.listar_roteiros()
    registros = estado["cruzeiros"]

    pendentes = [url for url in roteiros if not _ignorado(registros.get(url), hoje)]
    print(f"Cruzeiros: {len(roteiros)} roteiros de interesse ({len(roteiros) - len(pendentes)} ignorados "
          f"por não terem saída na janela); consultando {len(pendentes)}. "
          f"Dólar: R$ {cambio:.2f} ({fonte_cambio})")
    resultados = cruzeiros.consultar_roteiros(pendentes, chave_gemini)

    alertas, panorama, falhas, na_janela, sem_preco = [], [], 0, 0, 0
    for url, res in resultados.items():
        if "erro" in res:
            falhas += 1
            print(f"  ERRO: {res['erro']}")
            continue

        registro = registros.setdefault(url, regras.nova_entrada())
        if not res["datas_janela"]:
            registro["ignorar_ate"] = (hoje + timedelta(days=DIAS_IGNORAR_ROTEIRO)).isoformat()
            continue
        registro.pop("ignorar_ate", None)
        na_janela += 1

        if res["preco_usd"] is None:
            sem_preco += 1
            print(f"  AVISO: sem preço em {url}")
            continue

        panorama.append(
            {**roteiros[url], "url": url, "datas": res["datas"], "preco_usd": res["preco_usd"]}
        )
        preco_brl = res["preco_usd"] * cambio
        navio = roteiros[url]["navio"]
        motivos, media_usd = regras.avaliar_cruzeiro(registro, res["preco_usd"], preco_brl, navio=navio)
        if motivos:
            alertas.append(
                {
                    **roteiros[url],
                    "url": url,
                    "fonte": "The Cruise Web",
                    "categoria": regras.categoria_do_navio(navio),
                    "teto_brl": regras.teto_cruzeiro(navio),
                    "preco_usd": res["preco_usd"],
                    "preco_brl": preco_brl,
                    "cambio": cambio,
                    "datas_janela": res["datas_janela"],
                    "todas_as_saidas": res["datas"],
                    "media_anterior": media_usd,
                    "motivos": motivos,
                }
            )

    if pendentes and falhas == len(pendentes):
        raise cruzeiros.ErroCruzeiros("todas as consultas de roteiros falharam")
    print(f"  {na_janela} roteiro(s) com saída na janela; {sem_preco} sem preço; {falhas} falha(s); "
          f"{len(alertas)} alerta(s).")
    return alertas, panorama


def _referencia_cruiseweb(saida: dict, panorama: list[dict]) -> dict | None:
    """Acha, no The Cruise Web, o roteiro que contém esta saída do 123 Cruzeiros (mesmo navio, noites, porto e data)."""
    for roteiro in panorama:
        if (
            roteiro["noites"] == saida["noites"]
            and roteiro["porto"] == saida["porto"]
            and cruzeiros123.mesmo_navio(roteiro["navio"], saida["navio"])
            and saida["data"] in roteiro["datas"]
        ):
            return {"preco_usd": roteiro["preco_usd"], "url": roteiro["url"]}
    return None


def processar_123(estado: dict, panorama: list[dict]):
    """Segunda fonte: saídas do 123 Cruzeiros (preço por data). Lança ErroCruzeiros se tudo falhar."""
    cache = estado.setdefault("f123", {})
    resumo = cruzeiros123.coletar(cache)
    lidas = resumo["lidas"]
    print(f"123 Cruzeiros: {resumo['total']} saídas listadas; {resumo['novas_lidas']} novas lidas "
          f"(faltam {resumo['faltam']} para o cadastro completo); {len(resumo['ofertas'])} na sua janela; "
          f"{resumo['indisponiveis']} indisponíveis; {resumo['falhas']} falha(s).")
    if resumo["falhas"] and resumo["falhas"] >= max(lidas, 1):
        raise cruzeiros.ErroCruzeiros("123 Cruzeiros: todas as leituras falharam (o layout pode ter mudado)")
    if resumo["falhas"] > 5:
        print("  AVISO: muitas falhas de leitura no 123 Cruzeiros; vale conferir se o site mudou.")

    valor_cambio = (estado.get("cambio") or {}).get("valor")
    if not valor_cambio:
        valor_cambio, _ = cruzeiros.obter_cambio_usd_brl(estado.get("cambio"))
    registros = estado["cruzeiros"]

    alertas = []
    for url, saida in resumo["ofertas"]:
        registro = registros.setdefault(url, regras.nova_entrada())
        preco_brl = saida["preco_usd"] * valor_cambio
        motivos, media_usd = regras.avaliar_cruzeiro(
            registro, saida["preco_usd"], preco_brl, navio=saida["navio"]
        )
        if motivos:
            alertas.append(
                {
                    "linha": cruzeiros123.linha_da_url(url),
                    "navio": saida["navio"],
                    "categoria": regras.categoria_do_navio(saida["navio"]),
                    "teto_brl": regras.teto_cruzeiro(saida["navio"]),
                    "porto": saida["porto"],
                    "noites": saida["noites"],
                    "url": url,
                    "fonte": "123 Cruzeiros",
                    "saida_unica": True,
                    "cabine": saida["cabine"],
                    "preco_usd": saida["preco_usd"],
                    "preco_brl": preco_brl,
                    "cambio": valor_cambio,
                    "datas_janela": [saida["data"]],
                    "media_anterior": media_usd,
                    "motivos": motivos,
                    "referencia": _referencia_cruiseweb(saida, panorama),
                }
            )
    print(f"  {len(alertas)} alerta(s) do 123 Cruzeiros.")
    return alertas


# --- Execução ---------------------------------------------------------------

def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="não grava histórico nem envia e-mail")
    parser.add_argument("--sem-voos", action="store_true", help="pula os voos (não gasta buscas do SerpApi)")
    parser.add_argument("--resumo-agora", action="store_true", help="gera o resumo semanal já, mesmo fora do domingo")
    args = parser.parse_args()

    load_dotenv(PASTA / ".env")
    chave_serpapi = os.getenv("SERPAPI_API_KEY")
    token_travelpayouts = os.getenv("TRAVELPAYOUTS_API_KEY")
    chave_gemini = os.getenv("GEMINI_API_KEY")
    if not chave_serpapi and not args.sem_voos:
        print("Falta SERPAPI_API_KEY (arquivo .env ou Secrets do GitHub).")
        return 1

    estado = historico.carregar()
    falhas_totais = []  # componentes que falharam por completo

    alertas_voo = []
    if not args.sem_voos:
        alertas_voo, erros_voo, total_voo = processar_voos(estado, chave_serpapi, token_travelpayouts)
        if total_voo and len(erros_voo) == total_voo:
            falhas_totais.append("Voos: " + "; ".join(sorted(set(erros_voo))))

    alertas_cruzeiro, panorama = [], []
    try:
        alertas_cruzeiro, panorama = processar_cruzeiros(estado, chave_gemini)
    except cruzeiros.ErroCruzeiros as erro:
        print(f"ERRO nos cruzeiros (The Cruise Web): {erro}")
        falhas_totais.append(f"Cruzeiros (The Cruise Web): {erro}")

    try:
        alertas_cruzeiro += processar_123(estado, panorama)
    except cruzeiros.ErroCruzeiros as erro:
        print(f"ERRO nos cruzeiros (123 Cruzeiros): {erro}")
        falhas_totais.append(f"Cruzeiros (123 Cruzeiros): {erro}")
    alertas_cruzeiro.sort(key=lambda a: a["preco_brl"])

    if alertas_voo or alertas_cruzeiro:
        assunto = notificacao.montar_assunto(alertas_voo, alertas_cruzeiro)
        corpo = notificacao.formatar_alertas(alertas_voo, alertas_cruzeiro)
        print("\n" + assunto + "\n" + corpo)
        if not args.dry_run:
            html = notificacao.formatar_alertas_html(alertas_voo, alertas_cruzeiro)
            notificacao.enviar_email(assunto, corpo, html)
            print("E-mail de alertas enviado.")
    else:
        print("Nenhum alerta nesta execução.")

    if args.resumo_agora or resumo.deve_enviar(estado):
        dados_resumo = resumo.montar(estado)
        if not dados_resumo["cambio"]:
            print("Resumo semanal adiado: ainda não há cotação do dólar no histórico.")
        elif args.dry_run:
            print("\n(dry-run) Assunto: " + notificacao.montar_assunto_resumo(dados_resumo))
            print(notificacao.formatar_resumo(dados_resumo))
        else:
            try:
                notificacao.enviar_email(
                    notificacao.montar_assunto_resumo(dados_resumo),
                    notificacao.formatar_resumo(dados_resumo),
                    notificacao.formatar_resumo_html(dados_resumo),
                )
                resumo.registrar_envio(estado, dados_resumo)  # só marca como enviado se o e-mail saiu
                print("E-mail do resumo semanal enviado.")
            except Exception as erro:  # o resumo falhar não pode derrubar o resto; tenta de novo na próxima rodada
                print(f"Não foi possível enviar o resumo semanal: {erro}")

    if falhas_totais and not args.dry_run:
        try:
            notificacao.enviar_email(
                "⚠️ Monitor de Viagens: uma parte do agente falhou",
                "Nesta execução, não funcionou por completo:\n\n" + "\n".join(falhas_totais),
            )
        except Exception as erro:  # não esconder o erro original
            print(f"Também não foi possível enviar o e-mail de erro: {erro}")

    if args.dry_run:
        print("(dry-run: histórico não gravado)")
    else:
        historico.salvar(estado)

    return 1 if falhas_totais else 0


if __name__ == "__main__":
    sys.exit(main())
