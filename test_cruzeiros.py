"""Testes offline dos cruzeiros (sem rede). Rode com: python test_cruzeiros.py"""

import cruzeiros
from regras import ABAIXO_DO_TETO, QUEDA_15, avaliar_cruzeiro, categoria_do_navio, nova_entrada, teto_cruzeiro

BASE = "https://cruiseweb.com/cruise-lines"


def testa_filtro_de_roteiros():
    ok = cruzeiros.interessa(f"{BASE}/msc-cruises/ship-msc-seashore/6-nights-west-caribbean-from-miami-florida-1")
    assert ok == {"linha": "MSC", "navio": "Msc Seashore", "noites": 6, "porto": "Miami"}
    rcl = cruzeiros.interessa(
        f"{BASE}/royal-caribbean-international/ship-explorer-of-the-seas/6-night-perfect-day-from-fort-lauderdale-florida-1"
    )
    assert rcl["linha"] == "Royal Caribbean" and rcl["porto"] == "Fort Lauderdale"
    # noites fora de 6-7, porto fora da lista e companhia fora da lista são ignorados
    assert cruzeiros.interessa(f"{BASE}/msc-cruises/ship-msc-seashore/9-nights-west-caribbean-from-miami-florida") is None
    assert cruzeiros.interessa(f"{BASE}/msc-cruises/ship-msc-seashore/7-nights-from-tampa-florida") is None
    assert cruzeiros.interessa(f"{BASE}/carnival-cruise-line/ship-x/7-nights-from-miami-florida") is None


HTML_EXEMPLO = (
    "<html><head><script>var x = 1;</script></head><body><h1>6 nights West Caribbean</h1>"
    "<div>Sailing Nov 14, 2027 - Mar 5, 2028 from $529 per person* taxes and fees included</div>"
    '<script>{\\"departureDates\\":[{\\"date\\":\\"2027-11-14T16:00:00.000Z\\",\\"id\\":\\"a\\"},'
    '{\\"date\\":\\"2027-12-12T16:00:00.000Z\\",\\"id\\":\\"b\\"},'
    '{\\"date\\":\\"2028-03-05T16:00:00.000Z\\",\\"id\\":\\"c\\"}],\\"x\\":1}</script></body></html>'
)


def testa_extracao_de_preco_e_datas():
    r = cruzeiros.extrair_pagina(HTML_EXEMPLO)
    assert r["preco_usd"] == 529.0
    assert r["datas"] == ["2027-11-14", "2027-12-12", "2028-03-05"]
    assert r["usou_gemini"] is False


def testa_preco_com_milhar():
    r = cruzeiros.extrair_pagina("<p>from $1,469 per person*</p>")
    assert r["preco_usd"] == 1469.0


def testa_pagina_sem_preco_e_sem_gemini():
    r = cruzeiros.extrair_pagina("<p>nada de preço aqui</p>")
    assert r["preco_usd"] is None and r["datas"] == []


def testa_janela_com_tolerancia():
    datas = ["2027-11-11", "2027-11-12", "2027-11-14", "2027-12-12", "2027-12-13", "2028-01-09"]
    # janela 15/11 a 10/12, com 3 dias de tolerância: 12/11 a 13/12
    assert cruzeiros.datas_na_janela(datas) == ["2027-11-12", "2027-11-14", "2027-12-12", "2027-12-13"]


def testa_alerta_de_cruzeiro_pelo_preco_em_reais():
    entrada = nova_entrada()
    motivos, _ = avaliar_cruzeiro(entrada, preco_usd=529, preco_brl=2900, navio="MSC Seashore")  # meta: R$ 3.000
    assert ABAIXO_DO_TETO in motivos
    motivos, _ = avaliar_cruzeiro(entrada, preco_usd=529, preco_brl=2900, navio="MSC Seashore")
    assert motivos == []  # não repete o mesmo alerta
    motivos, _ = avaliar_cruzeiro(nova_entrada(), preco_usd=700, preco_brl=3900, navio="MSC World America")
    assert ABAIXO_DO_TETO not in motivos


def testa_teto_depende_da_categoria_do_navio():
    # nomes das duas fontes: "Msc World America" (The Cruise Web) e "MSC World America" (123 Cruzeiros)
    assert categoria_do_navio("Msc World America") == categoria_do_navio("MSC World America") == "novo"
    assert categoria_do_navio("MSC Seashore") == "moderno"
    assert categoria_do_navio("Independence Of The Seas") == "antigo"
    assert categoria_do_navio("Navio Que Nao Conheco") == "moderno"  # desconhecido: faixa do meio
    assert categoria_do_navio(None) == "moderno"
    assert teto_cruzeiro("MSC World America") > teto_cruzeiro("MSC Seashore") > teto_cruzeiro("MSC Opera")
    # o mesmo preço (R$ 3.400) é bom num navio novo, mas não no Seashore nem num navio antigo
    for navio, esperado in (("MSC World America", True), ("MSC Seashore", False), ("MSC Opera", False)):
        motivos, _ = avaliar_cruzeiro(nova_entrada(), preco_usd=600, preco_brl=3400, navio=navio)
        assert (ABAIXO_DO_TETO in motivos) is esperado, navio


def testa_queda_de_15_usa_dolar_e_nao_o_cambio():
    entrada = nova_entrada()
    for _ in range(3):
        avaliar_cruzeiro(entrada, preco_usd=1000, preco_brl=5700)
    # o dólar caiu 20% (preço em reais caiu), mas o preço em USD é o mesmo: não é promoção
    motivos, _ = avaliar_cruzeiro(entrada, preco_usd=1000, preco_brl=4560)
    assert QUEDA_15 not in motivos
    # preço em USD caiu 20% de verdade: promoção
    motivos, media = avaliar_cruzeiro(entrada, preco_usd=800, preco_brl=4560)
    assert QUEDA_15 in motivos and media == 1000


def testa_cambio_usa_a_proxima_fonte_quando_uma_falha():
    original = cruzeiros.FONTES_CAMBIO

    def quebrada():
        raise cruzeiros.requests.RequestException("429 Too Many Requests")

    try:
        cruzeiros.FONTES_CAMBIO = (("A", quebrada), ("B", lambda: 5.7), ("C", lambda: 9.9))
        assert cruzeiros.obter_cambio_usd_brl() == (5.7, "B")
    finally:
        cruzeiros.FONTES_CAMBIO = original


def testa_cambio_usa_a_cotacao_salva_se_tudo_falhar():
    original = cruzeiros.FONTES_CAMBIO

    def quebrada():
        raise cruzeiros.requests.RequestException("fora do ar")

    hoje = cruzeiros.date.today().isoformat()
    antiga = (cruzeiros.date.today() - cruzeiros.timedelta(days=30)).isoformat()
    try:
        cruzeiros.FONTES_CAMBIO = (("A", quebrada), ("B", quebrada))
        valor, fonte = cruzeiros.obter_cambio_usd_brl({"valor": 5.5, "data": hoje})
        assert valor == 5.5 and fonte.startswith("última cotação salva")
        for salvo in (None, {"valor": 5.5, "data": antiga}):  # sem cotação ou velha demais: erro
            try:
                cruzeiros.obter_cambio_usd_brl(salvo)
                assert False, "devia ter falhado"
            except cruzeiros.ErroCruzeiros:
                pass
    finally:
        cruzeiros.FONTES_CAMBIO = original


if __name__ == "__main__":
    testes = [f for nome, f in sorted(globals().items()) if nome.startswith("testa_")]
    for teste in testes:
        teste()
        print(f"ok  {teste.__name__}")
    print(f"{len(testes)} testes passaram.")
