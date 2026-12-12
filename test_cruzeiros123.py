"""Testes offline do 123 Cruzeiros (sem rede). Rode com: python test_cruzeiros123.py"""

import cruzeiros123 as c
import notificacao

HTML_OK = (
    "<html><head><title>Cruzeiro Caraíbas com saída de Miami, em Miami a partir de US$ 500 "
    "a bordo do MSC Seashore</title></head><body><script>var x=1;</script>"
    "<div>MSC Seashore 14/11/2027 7 d / 6 n Cabine interna Outras partidas Miami De Miami domingo "
    "14 nov. 2027 desde US$ 500 Ver disponibilidade</div></body></html>"
)
HTML_GENERICO = "<html><head><title>Cruzeiros Caraibas - Mexico 2026</title></head><body>13/12/2026 desde US$ 391</body></html>"
HTML_LAYOUT_NOVO = (
    "<html><head><title>Cruzeiro Caraíbas com saída de Miami, em Miami a partir de US$ 500 "
    "a bordo do MSC Seashore</title></head><body>layout totalmente diferente</body></html>"
)


HTML_PORTO_FORA = (
    "<html><head><title>Cruzeiro Caraíbas com saída de Pointe a pitre, em Pointe a pitre a partir de US$ 4536 "
    "a bordo do MSC World Europa</title></head><body>layout diferente</body></html>"
)


def testa_extracao_de_uma_saida():
    s = c.extrair_saida(HTML_OK)
    assert s == {
        "data": "2027-11-14", "noites": 6, "cabine": "interna", "porto_original": "Miami",
        "porto": "Miami", "navio": "MSC Seashore", "preco_usd": 500.0,
    }


def testa_classificacao_das_paginas():
    assert c.classificar(HTML_OK)[0] == c.OK
    assert c.classificar(HTML_GENERICO) == (c.INDISPONIVEL, None)  # saída que deixou de existir
    assert c.classificar(HTML_LAYOUT_NOVO) == (c.FALHA, None)  # parece saída, mas o layout mudou
    # porto fora da lista: descartada de uma vez, sem contar como falha (mesmo com layout diferente)
    assert c.classificar(HTML_PORTO_FORA) == (c.IRRELEVANTE, None)


def testa_filtro_de_urls_do_sitemap():
    base = "https://www.123cruzeiros.com.br"
    assert c.RE_URL_SAIDA.search(f"{base}/f-11675562-msc-msc-seashore-caribe")
    assert c.RE_URL_SAIDA.search(f"{base}/f-11615545-royal-caribbean-freedom-of-the-seas-caribe")
    assert c.RE_URL_SAIDA.search(f"{base}/f-2783652-norwegian-cruise-line-norwegian-joy-caribe")
    assert not c.RE_URL_SAIDA.search(f"{base}/f-1-costa-costa-toscana-mediterraneo")
    assert c.linha_da_url(f"{base}/f-11675562-msc-msc-seashore-caribe") == "MSC"
    assert c.linha_da_url(f"{base}/f-2783652-norwegian-cruise-line-norwegian-joy-caribe") == "Norwegian (NCL)"


def testa_relevancia():
    base = {"data": "2027-11-14", "noites": 6, "porto": "Miami"}
    assert c.e_relevante(base)
    assert not c.e_relevante({**base, "noites": 9})  # noites fora de 6-7
    assert not c.e_relevante({**base, "porto": None})  # porto fora da lista
    assert not c.e_relevante({**base, "data": "2028-01-31"})  # fora da janela
    assert c.e_relevante({**base, "data": "2027-12-12"})  # dentro da tolerância de 3 dias


def testa_portos_navios_e_numeros():
    assert c.normalizar_porto("Port Canaveral (Orlando)") == "Port Canaveral"
    assert c.normalizar_porto("Fort Lauderdale") == "Fort Lauderdale"
    assert c.normalizar_porto("Galveston") is None
    assert c.mesmo_navio("MSC Seashore", "Msc Seashore")
    assert c.mesmo_navio("Explorer of the Seas", "Explorer Of The Seas")
    assert not c.mesmo_navio("MSC Seashore", "MSC Seaside")
    assert c.numero_usd("1.234") == 1234.0 and c.numero_usd("564") == 564.0 and c.numero_usd("1.234,50") == 1234.5


def testa_coletar_le_uma_vez_e_so_rele_as_relevantes():
    urls = [
        "https://x/f-1-msc-msc-seashore-caribe",       # relevante
        "https://x/f-2-msc-msc-seashore-caribe",       # fora da janela
        "https://x/f-3-msc-msc-seashore-caribe",       # indisponível
    ]
    paginas = {
        urls[0]: HTML_OK,
        urls[1]: HTML_OK.replace("14/11/2027", "31/01/2028"),
        urls[2]: HTML_GENERICO,
    }
    leituras = []
    originais = (c.listar_saidas, c._baixar)
    c.listar_saidas = lambda: urls
    c._baixar = lambda u: (leituras.append(u), paginas[u])[1]
    original_sleep = c.time.sleep
    c.time.sleep = lambda s: None
    try:
        cache = {}
        r1 = c.coletar(cache)
        assert len(leituras) == 3 and r1["novas_lidas"] == 3 and r1["indisponiveis"] == 1
        assert [u for u, _ in r1["ofertas"]] == [urls[0]]
        leituras.clear()
        r2 = c.coletar(cache)  # segunda execução: só relê a relevante
        assert leituras == [urls[0]] and r2["novas_lidas"] == 0 and r2["faltam"] == 0
    finally:
        c.listar_saidas, c._baixar = originais
        c.time.sleep = original_sleep


def testa_email_com_saida_do_123_e_referencia():
    item = {
        "linha": "MSC", "navio": "MSC Seashore", "porto": "Miami", "noites": 6, "url": "https://x/f-1",
        "fonte": "123 Cruzeiros", "saida_unica": True, "cabine": "interna",
        "preco_usd": 500.0, "preco_brl": 2840.0, "cambio": 5.68, "datas_janela": ["2027-11-14"],
        "media_anterior": None, "motivos": ["ABAIXO_DO_TETO"],
        "referencia": {"preco_usd": 529.0, "url": "https://cruiseweb.com/y"},
    }
    html = notificacao.formatar_alertas_html([], [item])
    texto = notificacao.formatar_alertas([], [item])
    for esperado in ("123 Cruzeiros", "cabine <b>interna</b>", "The Cruise Web mostra a partir de US$ 529", "Ver esta saída"):
        assert esperado in html, esperado
    assert "fonte: 123 Cruzeiros" in texto and "US$ 529" in texto


if __name__ == "__main__":
    testes = [f for nome, f in sorted(globals().items()) if nome.startswith("testa_")]
    for teste in testes:
        teste()
        print(f"ok  {teste.__name__}")
    print(f"{len(testes)} testes passaram.")
