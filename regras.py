"""Regras de negócio: decide quando um preço merece alerta. Sem acesso à rede."""

from datetime import datetime
from typing import NamedTuple

from config import (
    COMPANHIAS,
    MELHORIA_MINIMA,
    MIN_HISTORICO,
    NAVIOS_ANTIGOS,
    NAVIOS_NOVOS,
    QUEDA_PROMO,
    TETO_VOO_BRL,
    TETOS_CRUZEIRO_BRL,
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


def _chave_navio(nome: str) -> str:
    return "".join(ch for ch in nome.lower() if ch.isalnum())


_NOVOS = {_chave_navio(n) for n in NAVIOS_NOVOS}
_ANTIGOS = {_chave_navio(n) for n in NAVIOS_ANTIGOS}


def categoria_do_navio(navio: str | None) -> str:
    """'novo', 'antigo' ou 'moderno' (padrão para navios que não estão nas listas do config.py)."""
    chave = _chave_navio(navio or "")
    if chave in _NOVOS:
        return "novo"
    if chave in _ANTIGOS:
        return "antigo"
    return "moderno"


def teto_cruzeiro(navio: str | None) -> float:
    """Teto em reais por pessoa para este navio."""
    return TETOS_CRUZEIRO_BRL[categoria_do_navio(navio)]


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
        motivos += _avaliar_preco(entrada, melhor_voo["preco"], melhor_voo["preco"] < TETO_VOO_BRL)

    return Avaliacao(motivos, melhor_voo, voo_geral, media_anterior)


def avaliar_cruzeiro(entrada: dict, preco_usd: float, preco_brl: float, agora: datetime | None = None,
                     navio: str | None = None):
    """Avalia o preço "a partir de" de um roteiro de cruzeiro.

    O histórico (e a queda de 15%) usa o preço em USD, para a variação do dólar não parecer
    promoção. A meta em reais compara com o preço já convertido, e o teto depende do navio.
    Devolve (motivos, média anterior em USD).
    """
    agora = agora or datetime.now()
    entrada["ultima_consulta"] = agora.isoformat(timespec="seconds")
    entrada["tinha_dados"] = True
    media_anterior = media(entrada["precos"])
    motivos = _avaliar_preco(entrada, preco_usd, preco_brl < teto_cruzeiro(navio))
    return motivos, media_anterior


def _avaliar_preco(entrada: dict, preco: float, abaixo_do_teto: bool) -> list[str]:
    """Decide se o preço merece alerta e atualiza o histórico da entrada."""
    motivos = []
    anteriores = entrada["precos"]
    ultimo = entrada["ultimo_alerta"]
    media_anterior = media(anteriores)

    e_novo_recorde = ultimo is None or preco < ultimo * (1 - MELHORIA_MINIMA)
    if e_novo_recorde:
        if abaixo_do_teto:
            motivos.append(ABAIXO_DO_TETO)
        if (
            len(anteriores) >= MIN_HISTORICO
            and media_anterior is not None
            and preco <= media_anterior * (1 - QUEDA_PROMO)
        ):
            motivos.append(QUEDA_15)

    if motivos:
        entrada["ultimo_alerta"] = preco

    entrada["precos"] = (anteriores + [preco])[-60:]
    entrada["menor"] = preco if entrada["menor"] is None else min(entrada["menor"], preco)
    return motivos
