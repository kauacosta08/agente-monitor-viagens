"""Envio de e-mail e montagem dos alertas (versão texto e versão HTML com cara de oferta)."""

import os
import smtplib
from email.message import EmailMessage
from html import escape

from config import (
    DURACAO_DIAS,
    MAX_CARTOES_CRUZEIRO,
    NOMES_DESTINOS,
    ORIGEM,
    PASSAGEIROS,
    QUEDA_PROMO,
    TETO_CRUZEIRO_BRL,
    TETOS_CRUZEIRO_BRL,
    TETO_VOO_BRL,
)
from regras import ABAIXO_DO_TETO, DATAS_ABERTAS, QUEDA_15

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465

VERDE, LARANJA, AZUL, CINZA = "#0a7d36", "#e8590c", "#0b5ed7", "#6b7280"


# --- Formatação ---------------------------------------------------------

def brl(valor: float) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


def usd(valor: float) -> str:
    return f"US$ {valor:,.0f}"


def data_br(iso: str) -> str:
    ano, mes, dia = iso.split("-")
    return f"{dia}/{mes}/{ano}"


def nome_destino(codigo: str) -> str:
    return NOMES_DESTINOS.get(codigo, codigo)


def link_google_flights(destino: str, ida: str, volta: str) -> str:
    return (
        "https://www.google.com/travel/flights?q="
        f"Flights%20from%20{ORIGEM}%20to%20{destino}%20on%20{ida}%20through%20{volta}"
    )


def percentual_queda(item: dict) -> float | None:
    """Queda do preço atual sobre a média anterior (voo: BRL; cruzeiro: USD)."""
    if item.get("melhor") and item.get("media_anterior"):
        return 1 - item["melhor"]["preco"] / item["media_anterior"]
    if item.get("preco_usd") and item.get("media_anterior"):
        return 1 - item["preco_usd"] / item["media_anterior"]
    return None


def selos(item: dict) -> list[tuple[str, str]]:
    """Lista de (texto, cor) dos selos de destaque do alerta (voo ou cruzeiro)."""
    lista = []
    if ABAIXO_DO_TETO in item["motivos"]:
        if item.get("melhor"):
            lista.append((f"🔥 ABAIXO DA META (−{brl(TETO_VOO_BRL - item['melhor']['preco'])})", VERDE))
        elif item.get("preco_brl"):
            teto = item.get("teto_brl", TETO_CRUZEIRO_BRL)
            lista.append((f"🔥 ABAIXO DA META (−{brl(teto - item['preco_brl'])})", VERDE))
    if QUEDA_15 in item["motivos"]:
        queda = percentual_queda(item)
        texto = f"📉 QUEDA DE {queda:.0%} SOBRE A MÉDIA" if queda else "📉 PROMOÇÃO"
        lista.append((texto, LARANJA))
    if DATAS_ABERTAS in item["motivos"]:
        lista.append(("🆕 TARIFAS ABERTAS PARA ESTAS DATAS", AZUL))
    if item.get("simulado"):
        lista.append(("EXEMPLO SIMULADO", CINZA))
    return lista


def montar_assunto(voos: list[dict], cruzeiros: list[dict] | None = None) -> str:
    cruzeiros = cruzeiros or []
    voos_na_meta = [i for i in voos if ABAIXO_DO_TETO in i["motivos"] and i.get("melhor")]
    cruzeiros_na_meta = [i for i in cruzeiros if ABAIXO_DO_TETO in i["motivos"]]
    if voos_na_meta:
        melhor = min(voos_na_meta, key=lambda i: i["melhor"]["preco"])
        return f"🔥 OFERTA DE VOO: {ORIGEM}→{melhor['destino']} por {brl(melhor['melhor']['preco'])} por pessoa"
    if cruzeiros_na_meta:
        melhor = min(cruzeiros_na_meta, key=lambda i: i["preco_brl"])
        return (
            f"🔥 OFERTA DE CRUZEIRO: {melhor['linha']} {melhor['noites']} noites "
            f"a partir de {brl(melhor['preco_brl'])} por pessoa"
        )
    if any(QUEDA_15 in i["motivos"] for i in voos + cruzeiros):
        return f"📉 Promoção: queda de preço em {len(voos) + len(cruzeiros)} item(ns)"
    return f"🆕 Tarifas abertas: {len(voos)} novidade(s) de voo"


# --- Versão texto (fallback) ---------------------------------------------

def _texto_voo(item: dict) -> list[str]:
    linhas = [
        f"{ORIGEM} -> {item['destino']} ({nome_destino(item['destino'])}) | "
        f"ida {data_br(item['ida'])} | volta {data_br(item['volta'])}"
    ]
    melhor, geral = item.get("melhor"), item.get("geral")
    if melhor:
        linhas.append(
            f"  >> {brl(melhor['preco'])} por pessoa ({', '.join(melhor['companhias'])}, "
            f"{melhor['escalas']} escala(s))"
        )
    else:
        linhas.append("  Há tarifas, mas nenhuma das companhias de interesse.")
    if geral and (not melhor or geral["preco"] < melhor["preco"]):
        linhas.append(f"  Mais barato de qualquer companhia: {brl(geral['preco'])} ({', '.join(geral['companhias'])})")
    linhas += [f"  * {texto}" for texto, _ in selos(item)]
    linhas.append(f"  Ver no Google Flights: {link_google_flights(item['destino'], item['ida'], item['volta'])}")
    return linhas + [""]


def _detalhes_cruzeiro(item: dict) -> dict:
    """Textos que mudam conforme a fonte: roteiro (The Cruise Web) ou saída única (123 Cruzeiros)."""
    fonte = item.get("fonte", "The Cruise Web")
    if item.get("saida_unica"):
        cabine = item.get("cabine", "interna")
        data = data_br(item["datas_janela"][0])
        saidas_txt = f"Saída: {data} | cabine {cabine}"
        saidas_html = f"📅 Saída: <b>{data}</b> · cabine <b>{escape(cabine)}</b>"
        nota = (
            f"Preço 'a partir de' desta saída, da cabine {cabine} (a mais barata disponível). "
            "Confirme a cabine externa no site."
        )
        botao = "Ver esta saída →"
    else:
        saidas_txt = "Saídas na sua janela: " + ", ".join(data_br(d) for d in item["datas_janela"])
        saidas_html = "📅 Saídas na sua janela: " + " · ".join(f"<b>{data_br(d)}</b>" for d in item["datas_janela"])
        todas = item.get("todas_as_saidas", [])
        periodo = f" ({data_br(todas[0])} a {data_br(todas[-1])})" if todas else ""
        nota = (
            f"Este é o menor preço entre todas as saídas do roteiro{periodo}, em geral da cabine mais "
            "barata (interna). Confirme a data e o preço da cabine externa no site."
        )
        botao = "Ver roteiro e datas →"
    ref = item.get("referencia")
    ref_txt = (
        f"The Cruise Web mostra a partir de {usd(ref['preco_usd'])} para este roteiro "
        "(menor entre todas as saídas)"
        if ref
        else ""
    )
    return {"fonte": fonte, "saidas_txt": saidas_txt, "saidas_html": saidas_html, "nota": nota,
            "botao": botao, "ref_txt": ref_txt, "ref_url": ref["url"] if ref else ""}


def _texto_categoria(item: dict) -> str:
    """' · navio novo (meta R$ 3.600)': mostra com que régua o navio foi avaliado."""
    if not item.get("categoria") or not item.get("teto_brl"):
        return ""
    return f" · navio {item['categoria']} (meta {brl(item['teto_brl'])})"


def _texto_cruzeiro(item: dict) -> list[str]:
    d = _detalhes_cruzeiro(item)
    linhas = [
        f"{item['linha']} | {item['navio']} | {item['noites']} noites saindo de {item['porto']} "
        f"(fonte: {d['fonte']}{_texto_categoria(item)})",
        f"  >> a partir de {brl(item['preco_brl'])} por pessoa, taxas incluídas "
        f"({usd(item['preco_usd'])} x câmbio R$ {item['cambio']:.2f})",
        f"  {d['saidas_txt']}",
    ]
    linhas += [f"  * {texto}" for texto, _ in selos(item)]
    if d["ref_txt"]:
        linhas.append(f"  {d['ref_txt']}: {d['ref_url']}")
    linhas.append(f"  Ver: {item['url']}")
    return linhas + [""]


def formatar_alertas(voos: list[dict], cruzeiros: list[dict] | None = None) -> str:
    cruzeiros = cruzeiros or []
    linhas = ["AGENTE MONITOR DE VIAGENS - ALERTAS", ""]
    if voos:
        linhas += [f"VOOS (por pessoa, ida e volta, saindo de {ORIGEM}, ~{DURACAO_DIAS} dias)", ""]
        for item in voos:
            linhas += _texto_voo(item)
    if cruzeiros:
        linhas += ["CRUZEIROS (por pessoa, taxas incluídas, preço 'a partir de')", ""]
        for item in cruzeiros:
            linhas += _texto_cruzeiro(item)
    return "\n".join(linhas)


# --- Versão HTML -----------------------------------------------------------

def _selo_html(texto: str, cor: str) -> str:
    return (
        f'<span style="display:inline-block;background:{cor};color:#ffffff;font-size:12px;'
        f'font-weight:bold;padding:5px 10px;border-radius:12px;margin:0 6px 6px 0;">{escape(texto)}</span>'
    )


def _moldura_cartao(item: dict, conteudo: str) -> str:
    cor_borda = VERDE if ABAIXO_DO_TETO in item["motivos"] else LARANJA if QUEDA_15 in item["motivos"] else AZUL
    if item.get("simulado"):
        cor_borda = CINZA
    selos_html = "".join(_selo_html(t, c) for t, c in selos(item))
    return f"""
    <tr><td style="padding:0 0 16px 0;">
      <table width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;
             border-left:8px solid {cor_borda};box-shadow:0 1px 3px rgba(0,0,0,0.12);">
        <tr><td style="padding:20px 22px;">
          <div style="margin-bottom:8px;">{selos_html}</div>
          {conteudo}
        </td></tr>
      </table>
    </td></tr>"""


def _botao_html(texto: str, link: str) -> str:
    return (
        f'<div style="margin-top:16px;"><a href="{escape(link)}" style="display:inline-block;background:{AZUL};'
        f'color:#ffffff;font-weight:bold;font-size:15px;text-decoration:none;padding:12px 22px;'
        f'border-radius:8px;">{escape(texto)}</a></div>'
    )


def _cartao_voo_html(item: dict) -> str:
    melhor, geral = item.get("melhor"), item.get("geral")
    destino = item["destino"]
    principal = melhor or geral

    bloco_preco = ""
    if principal:
        cor_preco = VERDE if ABAIXO_DO_TETO in item["motivos"] else "#111827"
        companhias = escape(", ".join(principal["companhias"]))
        bloco_preco = (
            f'<div style="font-size:40px;font-weight:bold;color:{cor_preco};line-height:1.1;">{brl(principal["preco"])}</div>'
            f'<div style="font-size:13px;color:{CINZA};margin-bottom:4px;">por pessoa, ida e volta</div>'
            f'<div style="font-size:14px;color:#374151;"><b>≈ {brl(principal["preco"] * PASSAGEIROS)}</b> '
            f'para {PASSAGEIROS} pessoas</div>'
            f'<div style="font-size:14px;color:#374151;margin-top:8px;">🛫 <b>{companhias}</b> · '
            f'{principal["escalas"]} escala(s)</div>'
        )

    aviso = ""
    if not melhor and geral:
        aviso = (
            '<div style="font-size:13px;color:#92400e;background:#fef3c7;padding:8px 10px;'
            'border-radius:8px;margin-top:10px;">Nenhuma das companhias de interesse '
            '(LATAM, Delta, American) nesta data. O preço acima é de outra companhia.</div>'
        )
    elif melhor and geral and geral["preco"] < melhor["preco"]:
        aviso = (
            f'<div style="font-size:13px;color:{CINZA};margin-top:10px;">Mais barato de qualquer companhia: '
            f'{brl(geral["preco"])} ({escape(", ".join(geral["companhias"]))})</div>'
        )

    conteudo = f"""
          <div style="font-size:20px;font-weight:bold;color:#111827;">
            ✈️ {ORIGEM} → {destino} <span style="font-weight:normal;color:{CINZA};">({escape(nome_destino(destino))})</span>
          </div>
          <div style="font-size:14px;color:#374151;margin:4px 0 14px 0;">
            📅 Ida <b>{data_br(item['ida'])}</b> · Volta <b>{data_br(item['volta'])}</b> ({DURACAO_DIAS} dias)
          </div>
          {bloco_preco}
          {aviso}
          {_botao_html("Ver no Google Flights →", link_google_flights(destino, item["ida"], item["volta"]))}"""
    return _moldura_cartao(item, conteudo)


def _cartao_cruzeiro_html(item: dict) -> str:
    cor_preco = VERDE if ABAIXO_DO_TETO in item["motivos"] else "#111827"
    d = _detalhes_cruzeiro(item)
    referencia_html = (
        f'<div style="font-size:13px;color:{CINZA};margin-top:8px;">🔎 {escape(d["ref_txt"])} · '
        f'<a href="{escape(d["ref_url"])}" style="color:{AZUL};">ver</a></div>'
        if d["ref_txt"]
        else ""
    )
    conteudo = f"""
          <div style="font-size:20px;font-weight:bold;color:#111827;">
            🚢 {escape(item['linha'])} <span style="font-weight:normal;color:{CINZA};">· {escape(item['navio'])}</span>
          </div>
          <div style="font-size:12px;color:{CINZA};">Fonte: {escape(d['fonte'])}{escape(_texto_categoria(item))}</div>
          <div style="font-size:14px;color:#374151;margin:4px 0 14px 0;">
            {item['noites']} noites · saindo de <b>{escape(item['porto'])}</b><br>
            {d['saidas_html']}
          </div>
          <div style="font-size:13px;color:{CINZA};">a partir de</div>
          <div style="font-size:40px;font-weight:bold;color:{cor_preco};line-height:1.1;">{brl(item['preco_brl'])}</div>
          <div style="font-size:13px;color:{CINZA};margin-bottom:4px;">por pessoa, taxas incluídas (ocupação dupla)</div>
          <div style="font-size:14px;color:#374151;">{usd(item['preco_usd'])} × câmbio R$ {item['cambio']:.2f}
            · <b>≈ {brl(item['preco_brl'] * PASSAGEIROS)}</b> para {PASSAGEIROS} pessoas (referência)</div>
          <div style="font-size:13px;color:#92400e;background:#fef3c7;padding:8px 10px;border-radius:8px;margin-top:10px;">
            {escape(d['nota'])}
          </div>
          {referencia_html}
          {_botao_html(d['botao'], item["url"])}"""
    return _moldura_cartao(item, conteudo)


def _resumo_cruzeiros_extras_html(itens: list[dict]) -> str:
    linhas = "".join(
        f'<li style="margin:4px 0;">{escape(i["linha"])} · {escape(i["navio"])} · {i["noites"]} noites · '
        f'{escape(i["porto"])} · <b>{brl(i["preco_brl"])}</b> · '
        f'<a href="{escape(i["url"])}" style="color:{AZUL};">ver</a></li>'
        for i in itens
    )
    return (
        '<tr><td style="padding:0 0 16px 0;"><div style="background:#ffffff;border-radius:12px;padding:16px 22px;'
        'font-size:14px;color:#374151;"><b>Outros roteiros de cruzeiro em destaque</b>'
        f'<ul style="margin:8px 0 0 18px;padding:0;">{linhas}</ul></div></td></tr>'
    )


def _titulo_secao_html(texto: str) -> str:
    return (
        f'<tr><td style="padding:4px 0 10px 0;font-size:16px;font-weight:bold;color:#111827;">{escape(texto)}</td></tr>'
    )


def formatar_alertas_html(voos: list[dict], cruzeiros: list[dict] | None = None, aviso_topo: str = "") -> str:
    cruzeiros = cruzeiros or []
    faixa = (
        f'<tr><td style="padding:0 0 16px 0;"><div style="background:#fef3c7;color:#92400e;font-size:13px;'
        f'padding:10px 14px;border-radius:8px;">{escape(aviso_topo)}</div></td></tr>'
        if aviso_topo
        else ""
    )
    secoes = ""
    if voos:
        secoes += _titulo_secao_html("✈️ Voos") + "".join(_cartao_voo_html(i) for i in voos)
    if cruzeiros:
        principais, extras = cruzeiros[:MAX_CARTOES_CRUZEIRO], cruzeiros[MAX_CARTOES_CRUZEIRO:]
        secoes += _titulo_secao_html("🚢 Cruzeiros") + "".join(_cartao_cruzeiro_html(i) for i in principais)
        if extras:
            secoes += _resumo_cruzeiros_extras_html(extras)

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#eef1f5;font-family:Arial,Helvetica,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f5;">
    <tr><td align="center" style="padding:20px 10px;">
      <table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">
        <tr><td style="background:{AZUL};border-radius:12px 12px 0 0;padding:24px 22px;">
          <div style="font-size:26px;font-weight:bold;color:#ffffff;">✈️🚢 ALERTA DE VIAGEM</div>
          <div style="font-size:14px;color:#dbeafe;margin-top:4px;">
            Metas por pessoa: voo {brl(TETO_VOO_BRL)} (ida e volta) · cruzeiro até {brl(TETOS_CRUZEIRO_BRL['novo'])} em navio novo, {brl(TETOS_CRUZEIRO_BRL['moderno'])} em moderno, {brl(TETOS_CRUZEIRO_BRL['antigo'])} em mais antigo (com taxas)
          </div>
        </td></tr>
        <tr><td style="height:16px;"></td></tr>
        {faixa}
        {secoes}
        <tr><td style="font-size:12px;color:{CINZA};text-align:center;padding:8px 0 0 0;">
          Agente Monitor de Viagens · preços sujeitos a mudança a qualquer momento.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


# --- Resumo semanal ----------------------------------------------------------

def _variacao_txt(variacao: float | None) -> str:
    if variacao is None:
        return "novo"
    if abs(variacao) < 0.005:
        return "= igual"
    return f"{'▼' if variacao < 0 else '▲'} {abs(variacao):.0%}"


def _vs_meta_txt(vs_meta: float) -> str:
    return f"{abs(vs_meta):.0%} abaixo da meta" if vs_meta < 0 else f"{vs_meta:.0%} acima da meta"


def _descricao_saida(item: dict) -> str:
    if item.get("data"):
        return f"saída {data_br(item['data'])}, cabine {item.get('cabine') or 'interna'}"
    return "menor preço do roteiro, pode ser de outra data (confira)"


def _semana_txt(item: dict, dados: dict) -> str:
    """' · semana: ▼ 5%' (vazio no primeiro resumo, quando ainda não há com o que comparar)."""
    if not dados["tem_resumo_anterior"]:
        return ""
    return f" · semana: {_variacao_txt(item['variacao'])}"


def montar_assunto_resumo(dados: dict) -> str:
    melhor = dados["cruzeiros"][0] if dados["cruzeiros"] else None
    partes = ["📋 Resumo semanal"]
    if melhor:
        partes.append(f"melhor cruzeiro {brl(melhor['preco_brl'])} ({melhor['navio']})")
    partes.append("voos: " + (f"a partir de {brl(dados['voos']['melhores'][0]['preco'])}" if dados["voos"]["melhores"]
                              else "datas ainda sem tarifa"))
    return " · ".join(partes)


def formatar_resumo(dados: dict) -> str:
    voos = dados["voos"]
    linhas = [f"RESUMO SEMANAL ({data_br(dados['data'])})", ""]
    linhas.append(f"CRUZEIROS: {dados['total_cruzeiros']} roteiros/saídas na janela; "
                  f"{dados['abaixo_da_meta']} abaixo da meta do navio. Câmbio R$ {dados['cambio']:.2f}.")
    linhas.append("Os melhores em relação à meta (por pessoa, taxas incluídas, preço 'a partir de'):")
    for i in dados["cruzeiros"]:
        linhas.append(
            f"  - {i['navio']} ({i['categoria']}) · {i['noites']} noites de {i['porto']} · {_descricao_saida(i)}: "
            f"{brl(i['preco_brl'])} ({_vs_meta_txt(i['vs_meta'])}){_semana_txt(i, dados)}"
        )
        linhas.append(f"    fonte: {i['fonte']} · {i['url']}")
    linhas += ["", "VOOS:"]
    if voos["melhores"]:
        for v in voos["melhores"]:
            linhas.append(f"  - {nome_destino(v['destino'])}: menor preço visto {brl(v['preco'])} por pessoa "
                          f"(ida {data_br(v['ida'])}, volta {data_br(v['volta'])})")
    else:
        linhas.append(f"  Ainda sem tarifas para as datas de nov/dez de 2027 ({voos['consultadas']} combinações "
                      "consultadas). O agente avisa quando o Google Flights abrir essas datas.")
    return "\n".join(linhas)


def formatar_resumo_html(dados: dict) -> str:
    voos = dados["voos"]

    linhas_cruz = ""
    for i in dados["cruzeiros"]:
        abaixo = i["vs_meta"] < 0
        cor = VERDE if abaixo else CINZA
        variacao = i["variacao"]
        cor_var = CINZA if variacao is None or abs(variacao) < 0.005 else (VERDE if variacao < 0 else "#c92a2a")
        linhas_cruz += f"""
          <tr><td style="padding:12px 0;border-top:1px solid #e5e7eb;">
            <div style="font-size:15px;font-weight:bold;color:#111827;">{escape(i['navio'])}
              <span style="font-weight:normal;font-size:12px;color:{CINZA};">· navio {escape(i['categoria'])}</span></div>
            <div style="font-size:13px;color:#374151;">{i['noites']} noites de {escape(i['porto'])} · {escape(_descricao_saida(i))}</div>
            <div style="margin-top:4px;">
              <span style="font-size:22px;font-weight:bold;color:{cor};">{brl(i['preco_brl'])}</span>
              <span style="font-size:13px;color:{cor};"> · {escape(_vs_meta_txt(i['vs_meta']))} ({brl(i['teto_brl'])})</span>
              <span style="font-size:13px;color:{cor_var};">{escape(_semana_txt(i, dados))}</span>
            </div>
            <div style="font-size:12px;color:{CINZA};">Fonte: {escape(i['fonte'])} ·
              <a href="{escape(i['url'])}" style="color:{AZUL};">ver</a></div>
          </td></tr>"""
    if not linhas_cruz:
        linhas_cruz = '<tr><td style="font-size:14px;color:#374151;">Nenhum cruzeiro na janela por enquanto.</td></tr>'

    if voos["melhores"]:
        corpo_voos = "".join(
            f'<div style="font-size:14px;color:#374151;margin:4px 0;">✈️ <b>{escape(nome_destino(v["destino"]))}</b>: '
            f'menor preço visto <b>{brl(v["preco"])}</b> por pessoa (ida {data_br(v["ida"])}, volta {data_br(v["volta"])})</div>'
            for v in voos["melhores"]
        )
    else:
        corpo_voos = (
            '<div style="font-size:14px;color:#374151;">Ainda sem tarifas para as datas de nov/dez de 2027 '
            f'({voos["consultadas"]} combinações já consultadas). O Google Flights ainda não abriu essas datas; '
            "o agente avisa assim que abrir.</div>"
        )

    nota_semana = "" if dados["tem_resumo_anterior"] else (
        '<div style="font-size:12px;color:#6b7280;margin-top:8px;">Este é o primeiro resumo: a variação da semana '
        "aparece a partir do próximo.</div>"
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#eef1f5;font-family:Arial,Helvetica,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f5;">
    <tr><td align="center" style="padding:20px 10px;">
      <table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">
        <tr><td style="background:{AZUL};border-radius:12px 12px 0 0;padding:24px 22px;">
          <div style="font-size:24px;font-weight:bold;color:#ffffff;">📋 RESUMO DA SEMANA</div>
          <div style="font-size:14px;color:#dbeafe;margin-top:4px;">
            {data_br(dados['data'])} · dólar R$ {dados['cambio']:.2f} · {dados['abaixo_da_meta']} de {dados['total_cruzeiros']} cruzeiros abaixo da meta do navio
          </div>
        </td></tr>
        <tr><td style="height:16px;"></td></tr>
        <tr><td style="padding:0 0 16px 0;"><div style="background:#ffffff;border-radius:12px;padding:18px 22px;">
          <div style="font-size:16px;font-weight:bold;color:#111827;margin-bottom:6px;">🚢 Cruzeiros: os melhores em relação à meta</div>
          <div style="font-size:12px;color:{CINZA};">Por pessoa, taxas incluídas, preço "a partir de" (em geral cabine interna).</div>
          <table width="100%" cellpadding="0" cellspacing="0" style="margin-top:6px;">{linhas_cruz}</table>
          {nota_semana}
        </div></td></tr>
        <tr><td style="padding:0 0 16px 0;"><div style="background:#ffffff;border-radius:12px;padding:18px 22px;">
          <div style="font-size:16px;font-weight:bold;color:#111827;margin-bottom:8px;">✈️ Voos</div>
          {corpo_voos}
        </div></td></tr>
        <tr><td style="font-size:12px;color:{CINZA};text-align:center;padding:8px 0 0 0;">
          Agente Monitor de Viagens · resumo enviado todo domingo; alertas de oferta continuam chegando na hora.
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""


# --- Envio -------------------------------------------------------------------

def enviar_email(assunto: str, corpo: str, corpo_html: str | None = None) -> None:
    usuario = os.getenv("EMAIL_USER")
    senha = os.getenv("EMAIL_APP_PASSWORD")
    destino = os.getenv("EMAIL_TO")
    if not (usuario and senha and destino):
        raise RuntimeError("Faltam EMAIL_USER, EMAIL_APP_PASSWORD ou EMAIL_TO.")

    mensagem = EmailMessage()
    mensagem["Subject"] = assunto
    mensagem["From"] = usuario
    mensagem["To"] = destino
    mensagem.set_content(corpo)
    if corpo_html:
        mensagem.add_alternative(corpo_html, subtype="html")

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as servidor:
        servidor.login(usuario, senha.replace(" ", ""))
        servidor.send_message(mensagem)
