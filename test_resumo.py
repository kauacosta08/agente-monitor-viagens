"""Testes offline do resumo semanal (sem rede). Rode com: python test_resumo.py"""

from datetime import date, datetime

import notificacao
import resumo

DOMINGO = datetime(2026, 12, 13, 9, 0, tzinfo=resumo.BRASILIA)
SEGUNDA = datetime(2026, 12, 14, 9, 0, tzinfo=resumo.BRASILIA)
HOJE = date(2026, 12, 13)
BASE = "https://cruiseweb.com/cruise-lines"
URL_CW = f"{BASE}/msc-cruises/ship-msc-seashore/6-nights-west-caribbean-from-miami-florida-1"
URL_123 = "https://www.123cruzeiros.com.br/f-1-msc-msc-seashore-caribe"


def estado_exemplo() -> dict:
    return {
        "cambio": {"valor": 5.7, "data": "2026-12-13"},
        "f123": {
            URL_123: {"relevante": True, "preco_usd": 500.0, "navio": "MSC Seashore", "noites": 6,
                      "porto": "Miami", "data": "2027-11-14", "cabine": "interna"},
            "https://www.123cruzeiros.com.br/f-2-msc-msc-opera-caribe": {
                "relevante": False, "preco_usd": 300.0, "navio": "MSC Opera", "noites": 7,
                "porto": "Miami", "data": "2027-03-01", "cabine": "interna"},
            "https://www.123cruzeiros.com.br/f-3-msc-msc-world-america-caribe": {
                "relevante": True, "preco_usd": 640.0, "navio": "MSC World America", "noites": 7,
                "porto": "Miami", "data": "2027-11-21", "cabine": "interna"},
        },
        "cruzeiros": {
            # o mesmo Seashore/6 noites/Miami no The Cruise Web, mais caro: o 123 deve vencer
            URL_CW: {"precos": [529.0], "ultima_consulta": "2026-12-13T09:00:00", "tinha_dados": True},
            # roteiro fora da janela (ignorado) e entrada antiga demais
            f"{BASE}/msc-cruises/ship-msc-grandiosa/7-nights-east-caribbean-from-port-canaveral-florida": {
                "precos": [], "ignorar_ate": "2026-12-20", "ultima_consulta": None},
            # roteiro só do The Cruise Web (sem data certa), consultado hoje
            f"{BASE}/norwegian-cruise-line/ship-norwegian-aqua/7-night-caribbean-from-port-canaveral-florida": {
                "precos": [800.0], "ultima_consulta": "2026-12-13T09:00:00"},
            f"{BASE}/royal-caribbean-international/ship-explorer-of-the-seas/6-night-perfect-day-from-fort-lauderdale-florida-1": {
                "precos": [534.0], "ultima_consulta": "2026-11-01T09:00:00"},
            URL_123: {"precos": [500.0], "ultima_consulta": "2026-12-13T09:00:00"},  # entrada do 123: não é do CW
        },
        "voos": {},
    }


def testa_so_envia_no_domingo_e_uma_vez():
    assert resumo.deve_enviar({}, DOMINGO) is True
    assert resumo.deve_enviar({}, SEGUNDA) is False
    assert resumo.deve_enviar({"resumo": {"data": "2026-12-13"}}, DOMINGO) is False  # já enviado hoje
    assert resumo.deve_enviar({"resumo": {"data": "2026-12-06"}}, DOMINGO) is True


def testa_montagem_sem_repetir_e_na_ordem_da_meta():
    dados = resumo.montar(estado_exemplo(), HOJE)
    navios = [i["navio"] for i in dados["cruzeiros"]]
    assert navios.count("MSC Seashore") == 1  # a mesma viagem nas duas fontes aparece uma vez
    assert "MSC Opera" not in navios  # saída fora da janela (relevante = False)
    seashore = next(i for i in dados["cruzeiros"] if i["navio"] == "MSC Seashore")
    assert seashore["fonte"] == "123 Cruzeiros" and seashore["preco_usd"] == 500.0
    assert seashore["teto_brl"] == 3000 and seashore["categoria"] == "moderno"
    # 500 x 5,7 = 2.850 (5% abaixo de 3.000) vem antes de 640 x 5,7 = 3.648 (1% acima de 3.600)
    # e de 800 x 5,7 = 4.560 do Norwegian Aqua (27% acima de 3.600)
    assert navios == ["MSC Seashore", "MSC World America", "Norwegian Aqua"]
    assert dados["abaixo_da_meta"] == 1 and dados["total_cruzeiros"] == 3


def testa_variacao_desde_o_resumo_anterior():
    estado = estado_exemplo()
    primeiro = resumo.montar(estado, HOJE)
    assert primeiro["cruzeiros"][0]["variacao"] is None and primeiro["tem_resumo_anterior"] is False
    resumo.registrar_envio(estado, primeiro)
    assert estado["resumo"]["data"] == "2026-12-13"
    estado["f123"][URL_123]["preco_usd"] = 450.0  # caiu 10% na semana
    segundo = resumo.montar(estado, date(2026, 12, 20))
    seashore = next(i for i in segundo["cruzeiros"] if i["navio"] == "MSC Seashore")
    assert round(seashore["variacao"], 2) == -0.10 and segundo["tem_resumo_anterior"] is True


def testa_voos_sem_tarifa_e_com_tarifa():
    assert resumo.montar(estado_exemplo(), HOJE)["voos"]["melhores"] == []
    estado = estado_exemplo()
    estado["voos"] = {
        "MIA|2027-11-20|2027-12-08": {"menor": 5200.0, "ultima_consulta": "2026-12-13T09:00:00"},
        "MIA|2027-11-25|2027-12-13": {"menor": 4900.0, "ultima_consulta": "2026-12-13T09:00:00"},
        "MCO|2027-11-20|2027-12-08": {"menor": None, "ultima_consulta": "2026-12-13T09:00:00"},
    }
    voos = resumo.montar(estado, HOJE)["voos"]
    assert voos["consultadas"] == 3
    assert voos["melhores"] == [{"destino": "MIA", "preco": 4900.0, "ida": "2027-11-25", "volta": "2027-12-13"}]


def testa_textos_do_email():
    dados = resumo.montar(estado_exemplo(), HOJE)
    assunto = notificacao.montar_assunto_resumo(dados)
    assert "MSC Seashore" in assunto and "datas ainda sem tarifa" in assunto
    texto = notificacao.formatar_resumo(dados)
    assert "MSC Seashore" in texto and "5% abaixo da meta" in texto and "Ainda sem tarifas" in texto
    html = notificacao.formatar_resumo_html(dados)
    assert "RESUMO DA SEMANA" in html and "primeiro resumo" in html and "123 Cruzeiros" in html
    assert "semana:" not in texto  # primeiro resumo: ainda não há variação para mostrar
    assert "pode ser de outra data" in texto  # preço do The Cruise Web não tem data certa

    estado = estado_exemplo()
    resumo.registrar_envio(estado, dados)
    estado["f123"][URL_123]["preco_usd"] = 450.0
    segundo = resumo.montar(estado, date(2026, 12, 20))
    assert "semana: ▼ 10%" in notificacao.formatar_resumo(segundo)


if __name__ == "__main__":
    testes = [v for k, v in sorted(globals().items()) if k.startswith("testa_")]
    for teste in testes:
        teste()
        print("ok ", teste.__name__)
    print(f"{len(testes)} testes passaram.")
