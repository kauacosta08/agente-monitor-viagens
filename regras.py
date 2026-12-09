"""Regras de negócio: decide quando um preço merece alerta. Sem acesso à rede."""

from datetime import datetime
from typing import NamedTuple

from config import (
    COMPANHIAS,
    MELHORIA_MINIMA,
    MIN_HISTORICO,
    QUEDA_PROMO,
    TETO_VOO_BRL,
)

DATAS_ABERTAS = "DATAS_ABERTAS"
ABAIXO_DO_TETO = "ABAIXO_DO_TETO"
QUEDA_15 = "QUEDA_15"


def nova_entrada() -> dict:
    return {
        "precos": [],
        "menor": None,
        "ultimo_alerta": None,
        "tinha_dados": False,
        "ultima_consulta": None,
    }


def de_interesse(voo: dict) -> bool:
    """True se todas as companhias do itinerário são as que você quer."""
    companhias = voo.get("companhias", [])
    return bool(companhias) and all(
        any(nome_ok in companhia.lower() for nome_ok in COMPANHIAS) for companhia in companhias
    )


def media(precos: list) -> float | None:
    return sum(precos) / len(precos) if precos else None


class Avaliacao(NamedTuple):
    motivos: list
    melhor_voo: dict | None  # o mais barato entre as companhias de interesse
    voo_geral: dict | None  # o mais barato entre todas as companhias
    media_anterior: float | None  # média dos preços já vistos, antes desta consulta


def avaliar(entrada: dict, voos: list[dict], agora: datetime | None = None) -> Avaliacao:
    """Atualiza a entrada do histórico e devolve o resultado da avaliação."""
    agora = agora or datetime.now()
    motivos = []

    de_interesse_voos = [v for v in voos if de_interesse(v)]
    melhor_voo = min(de_interesse_voos, key=lambda v: v["preco"], default=None)
    voo_geral = min(voos, key=lambda v: v["preco"], default=None)
    media_anterior = media(entrada["precos"])

    entrada["ultima_consulta"] = agora.isoformat(timespec="seconds")

    if voos and not entrada["tinha_dados"]:
        motivos.append(DATAS_ABERTAS)
    if voos:
        entrada["tinha_dados"] = True

    if melhor_voo is not None:
        preco = melhor_voo["preco"]
        anteriores = entrada["precos"]
        ultimo = entrada["ultimo_alerta"]

        e_novo_recorde = ultimo is None or preco < ultimo * (1 - MELHORIA_MINIMA)
        if e_novo_recorde:
            if preco < TETO_VOO_BRL:
                motivos.append(ABAIXO_DO_TETO)
            if (
                len(anteriores) >= MIN_HISTORICO
                and media_anterior is not None
                and preco <= media_anterior * (1 - QUEDA_PROMO)
            ):
                motivos.append(QUEDA_15)

        if ABAIXO_DO_TETO in motivos or QUEDA_15 in motivos:
            entrada["ultimo_alerta"] = preco

        entrada["precos"] = (anteriores + [preco])[-60:]
        entrada["menor"] = preco if entrada["menor"] is None else min(entrada["menor"], preco)

    return Avaliacao(motivos, melhor_voo, voo_geral, media_anterior)
