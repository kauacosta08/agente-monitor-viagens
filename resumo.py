"""Resumo semanal: panorama dos preços mesmo quando não há alerta. Lê só o historico.json (sem rede)."""

from datetime import date, datetime, timedelta, timezone

import cruzeiros
import regras
from config import DIA_DO_RESUMO, RESUMO_TOP_CRUZEIROS

# O Brasil não tem horário de verão desde 2019, então um deslocamento fixo de -3 h basta.
BRASILIA = timezone(timedelta(hours=-3))
MAX_DIAS_SEM_CONSULTA = 3  # preço de roteiro não consultado há mais que isso não entra no resumo


def agora_brasilia() -> datetime:
    return datetime.now(BRASILIA)


def deve_enviar(estado: dict, agora: datetime | None = None) -> bool:
    """True no dia do resumo (domingo, hora de Brasília), uma vez só por dia."""
    agora = agora or agora_brasilia()
    ultimo = estado.get("resumo", {}).get("data")
    return agora.weekday() == DIA_DO_RESUMO and ultimo != agora.date().isoformat()


def _chave(navio: str, noites: int, porto: str, data: str | None) -> str:
    return f"{regras._chave_navio(navio)}|{noites}|{porto}|{data or ''}"


def _itens_cruzeiro(estado: dict, hoje: date) -> list[dict]:
    """Todos os preços de cruzeiro atuais, das duas fontes, sem repetir navio/noites/porto."""
    itens = []

    # 123 Cruzeiros: uma entrada por saída (data), só as dentro da janela.
    for url, saida in estado.get("f123", {}).items():
        if saida.get("relevante") and saida.get("preco_usd"):
            itens.append({
                "fonte": "123 Cruzeiros", "url": url, "navio": saida["navio"], "noites": saida["noites"],
                "porto": saida["porto"], "data": saida["data"], "cabine": saida.get("cabine"),
                "preco_usd": saida["preco_usd"],
            })

    # The Cruise Web: um preço por roteiro (o menor entre as saídas). Entradas do 123 também ficam em
    # estado["cruzeiros"], mas cruzeiros.interessa() só reconhece as URLs do The Cruise Web.
    for url, registro in estado.get("cruzeiros", {}).items():
        info = cruzeiros.interessa(url)
        if not info or not registro.get("precos") or registro.get("ignorar_ate"):
            continue
        consulta = registro.get("ultima_consulta")
        if not consulta or datetime.fromisoformat(consulta).date() < hoje - timedelta(days=MAX_DIAS_SEM_CONSULTA):
            continue
        itens.append({
            "fonte": "The Cruise Web", "url": url, "navio": info["navio"], "noites": info["noites"],
            "porto": info["porto"], "data": None, "cabine": None, "preco_usd": registro["precos"][-1],
        })

    # Mesmo navio, noites e porto nas duas fontes: fica o mais barato (o 123 vence o empate, pois tem data).
    melhores = {}
    for item in sorted(itens, key=lambda i: (i["preco_usd"], i["fonte"] != "123 Cruzeiros")):
        melhores.setdefault((regras._chave_navio(item["navio"]), item["noites"], item["porto"]), item)
    return list(melhores.values())


def _voos(estado: dict) -> dict:
    """Menor preço já visto por destino (companhias de interesse) e quantas consultas já foram feitas."""
    melhores, consultadas = {}, 0
    for chave, registro in estado.get("voos", {}).items():
        destino, ida, volta = chave.split("|")
        if registro.get("ultima_consulta"):
            consultadas += 1
        menor = registro.get("menor")
        if menor is not None and (destino not in melhores or menor < melhores[destino]["preco"]):
            melhores[destino] = {"destino": destino, "preco": menor, "ida": ida, "volta": volta}
    return {"melhores": sorted(melhores.values(), key=lambda v: v["preco"]), "consultadas": consultadas}


def montar(estado: dict, hoje: date | None = None) -> dict:
    """Junta tudo o que o resumo mostra. O estado não é alterado."""
    hoje = hoje or agora_brasilia().date()
    cambio = (estado.get("cambio") or {}).get("valor")
    anteriores = estado.get("resumo", {}).get("precos", {})

    itens = []
    for item in _itens_cruzeiro(estado, hoje):
        preco_brl = item["preco_usd"] * cambio if cambio else None
        if preco_brl is None:
            continue
        teto = regras.teto_cruzeiro(item["navio"])
        chave = _chave(item["navio"], item["noites"], item["porto"], item["data"])
        anterior = anteriores.get(chave)
        itens.append({
            **item,
            "chave": chave,
            "categoria": regras.categoria_do_navio(item["navio"]),
            "preco_brl": preco_brl,
            "teto_brl": teto,
            "vs_meta": preco_brl / teto - 1,  # negativo = abaixo da meta
            "variacao": item["preco_usd"] / anterior - 1 if anterior else None,
        })
    itens.sort(key=lambda i: i["vs_meta"])

    return {
        "data": hoje.isoformat(),
        "cambio": cambio,
        "cruzeiros": itens[:RESUMO_TOP_CRUZEIROS],
        "total_cruzeiros": len(itens),
        "abaixo_da_meta": sum(1 for i in itens if i["vs_meta"] < 0),
        "tem_resumo_anterior": bool(anteriores),
        "voos": _voos(estado),
        "precos_atuais": {i["chave"]: i["preco_usd"] for i in itens},
    }


def registrar_envio(estado: dict, dados: dict) -> None:
    """Guarda a data e os preços de hoje, para o próximo resumo mostrar a variação."""
    estado["resumo"] = {"data": dados["data"], "precos": dados["precos_atuais"]}
