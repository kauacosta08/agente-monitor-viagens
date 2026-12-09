"""Testes simples das regras de alerta. Rode com: python test_regras.py"""

from regras import (
    ABAIXO_DO_TETO,
    DATAS_ABERTAS,
    QUEDA_15,
    avaliar,
    de_interesse,
    nova_entrada,
)


def voo(preco, *companhias):
    return {"preco": preco, "companhias": list(companhias), "escalas": 1}


def testa_filtro_de_companhias():
    assert de_interesse(voo(1, "LATAM"))
    assert de_interesse(voo(1, "Delta", "American"))
    assert not de_interesse(voo(1, "COPA"))
    assert not de_interesse(voo(1, "LATAM", "Gol"))  # uma companhia fora da lista reprova
    assert not de_interesse(voo(1))


def testa_sem_tarifas_nao_alerta():
    entrada = nova_entrada()
    av = avaliar(entrada, [])
    assert av.motivos == [] and av.melhor_voo is None and av.voo_geral is None
    assert entrada["tinha_dados"] is False


def testa_datas_abertas_avisa_uma_vez():
    entrada = nova_entrada()
    assert avaliar(entrada, [voo(8000, "COPA")]).motivos == [DATAS_ABERTAS]
    assert avaliar(entrada, [voo(8000, "COPA")]).motivos == []


def testa_abaixo_do_teto_e_nao_repete():
    entrada = nova_entrada()
    av = avaliar(entrada, [voo(3500, "LATAM")])
    assert ABAIXO_DO_TETO in av.motivos and av.melhor_voo["preco"] == 3500
    assert avaliar(entrada, [voo(3500, "LATAM")]).motivos == []  # mesmo preço: não repete
    assert ABAIXO_DO_TETO in avaliar(entrada, [voo(3000, "LATAM")]).motivos  # mais barato: avisa


def testa_acima_do_teto_nao_alerta():
    av = avaliar(nova_entrada(), [voo(4500, "Delta")])
    assert ABAIXO_DO_TETO not in av.motivos and QUEDA_15 not in av.motivos


def testa_queda_de_15_por_cento_mesmo_acima_do_teto():
    entrada = nova_entrada()
    for _ in range(3):
        avaliar(entrada, [voo(6000, "American")])
    av = avaliar(entrada, [voo(5000, "American")])  # -16,7% sobre a média 6000
    assert QUEDA_15 in av.motivos and ABAIXO_DO_TETO not in av.motivos
    assert av.media_anterior == 6000


def testa_queda_pequena_nao_alerta():
    entrada = nova_entrada()
    for _ in range(3):
        avaliar(entrada, [voo(6000, "American")])
    assert avaliar(entrada, [voo(5400, "American")]).motivos == []  # só -10%


def testa_companhia_fora_da_lista_nao_gera_alerta_de_preco():
    av = avaliar(nova_entrada(), [voo(2000, "COPA")])
    assert av.melhor_voo is None and av.voo_geral["preco"] == 2000
    assert ABAIXO_DO_TETO not in av.motivos


if __name__ == "__main__":
    testes = [f for nome, f in sorted(globals().items()) if nome.startswith("testa_")]
    for teste in testes:
        teste()
        print(f"ok  {teste.__name__}")
    print(f"{len(testes)} testes passaram.")
