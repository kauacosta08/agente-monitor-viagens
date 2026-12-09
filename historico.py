"""Memória do agente: lê e grava o historico.json."""

import json

from config import ARQUIVO_HISTORICO
from regras import nova_entrada


def carregar() -> dict:
    if ARQUIVO_HISTORICO.exists():
        with open(ARQUIVO_HISTORICO, encoding="utf-8") as arquivo:
            estado = json.load(arquivo)
    else:
        estado = {}
    estado.setdefault("voos", {})
    estado.setdefault("cruzeiros", {})
    estado.setdefault("cursor", 0)
    return estado


def salvar(estado: dict) -> None:
    with open(ARQUIVO_HISTORICO, "w", encoding="utf-8") as arquivo:
        json.dump(estado, arquivo, ensure_ascii=False, indent=2, sort_keys=True)
        arquivo.write("\n")


def entrada(estado: dict, destino: str, ida: str, volta: str) -> dict:
    """Devolve (criando se preciso) o registro de uma rota e par de datas."""
    chave = f"{destino}|{ida}|{volta}"
    return estado["voos"].setdefault(chave, nova_entrada())
