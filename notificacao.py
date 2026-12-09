"""Envio de e-mail e montagem dos alertas (versão texto e versão HTML com cara de oferta)."""

import os
import smtplib
from email.message import EmailMessage
from html import escape

from config import DURACAO_DIAS, NOMES_DESTINOS, ORIGEM, PASSAGEIROS, QUEDA_PROMO, TETO_VOO_BRL
from regras import ABAIXO_DO_TETO, DATAS_ABERTAS, QUEDA_15

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465

VERDE, LARANJA, AZUL, CINZA = "#0a7d36", "#e8590c", "#0b5ed7", "#6b7280"


# --- Formatação ---------------------------------------------------------

def brl(valor: float) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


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
    melhor, media = item.get("melhor"), item.get("media_anterior")
    if melhor and media:
        return 1 - melhor["preco"] / media
    return None


def selos(item: dict) -> list[tuple[str, str]]:
    """Lista de (texto, cor) dos selos de destaque do alerta."""
    lista = []
    if ABAIXO_DO_TETO in item["motivos"] and item.get("melhor"):
        economia = TETO_VOO_BRL - item["melhor"]["preco"]
        lista.append((f"🔥 ABAIXO DA META (−{brl(economia)})", VERDE))
    if QUEDA_15 in item["motivos"]:
        queda = percentual_queda(item)
        texto = f"📉 QUEDA DE {queda:.0%} SOBRE A MÉDIA" if queda else "📉 PROMOÇÃO"
        lista.append((texto, LARANJA))
    if DATAS_ABERTAS in item["motivos"]:
        lista.append(("🆕 TARIFAS ABERTAS PARA ESTAS DATAS", AZUL))
    if item.get("simulado"):
        lista.append(("EXEMPLO SIMULADO", CINZA))
    return lista


def montar_assunto(itens: list[dict]) -> str:
    precos = [i["melhor"]["preco"] for i in itens if i.get("melhor")]
    if any(ABAIXO_DO_TETO in i["motivos"] for i in itens) and precos:
        melhor = min((i for i in itens if i.get("melhor")), key=lambda i: i["melhor"]["preco"])
        rota = f"{ORIGEM}→{melhor['destino']}"
        return f"🔥 OFERTA DE VOO: {rota} por {brl(melhor['melhor']['preco'])} por pessoa"
    if any(QUEDA_15 in i["motivos"] for i in itens):
        return f"📉 Promoção de voo: queda de preço em {len(itens)} rota(s)"
    return f"🆕 Tarifas abertas: {len(itens)} novidade(s) de voo"


# --- Versão texto (fallback) ---------------------------------------------

def formatar_alertas(itens: list[dict]) -> str:
    linhas = [
        "AGENTE MONITOR DE VIAGENS - ALERTA DE VOOS",
        f"Preços por pessoa, ida e volta, saindo de {ORIGEM} (viagem de ~{DURACAO_DIAS} dias).",
        "",
    ]
    for item in itens:
        linhas.append(
            f"{ORIGEM} -> {item['destino']} ({nome_destino(item['destino'])}) | "
            f"ida {data_br(item['ida'])} | volta {data_br(item['volta'])}"
        )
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
        for texto, _ in selos(item):
            linhas.append(f"  * {texto}")
        linhas.append(f"  Ver no Google Flights: {link_google_flights(item['destino'], item['ida'], item['volta'])}")
        linhas.append("")
    return "\n".join(linhas)


# --- Versão HTML -----------------------------------------------------------

def _selo_html(texto: str, cor: str) -> str:
    return (
        f'<span style="display:inline-block;background:{cor};color:#ffffff;font-size:12px;'
        f'font-weight:bold;padding:5px 10px;border-radius:12px;margin:0 6px 6px 0;">{escape(texto)}</span>'
    )


def _cartao_html(item: dict) -> str:
    melhor, geral = item.get("melhor"), item.get("geral")
    destino = item["destino"]
    principal = melhor or geral
    cor_borda = VERDE if ABAIXO_DO_TETO in item["motivos"] else LARANJA if QUEDA_15 in item["motivos"] else AZUL
    if item.get("simulado"):
        cor_borda = CINZA

    selos_html = "".join(_selo_html(t, c) for t, c in selos(item))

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
    else:
        bloco_preco = ""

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

    link = link_google_flights(destino, item["ida"], item["volta"])
    return f"""
    <tr><td style="padding:0 0 16px 0;">
      <table width="100%" cellpadding="0" cellspacing="0" style="background:#ffffff;border-radius:12px;
             border-left:8px solid {cor_borda};box-shadow:0 1px 3px rgba(0,0,0,0.12);">
        <tr><td style="padding:20px 22px;">
          <div style="margin-bottom:8px;">{selos_html}</div>
          <div style="font-size:20px;font-weight:bold;color:#111827;">
            {ORIGEM} → {destino} <span style="font-weight:normal;color:{CINZA};">({escape(nome_destino(destino))})</span>
          </div>
          <div style="font-size:14px;color:#374151;margin:4px 0 14px 0;">
            📅 Ida <b>{data_br(item['ida'])}</b> · Volta <b>{data_br(item['volta'])}</b> ({DURACAO_DIAS} dias)
          </div>
          {bloco_preco}
          {aviso}
          <div style="margin-top:16px;">
            <a href="{escape(link)}" style="display:inline-block;background:{AZUL};color:#ffffff;
               font-weight:bold;font-size:15px;text-decoration:none;padding:12px 22px;border-radius:8px;">
               Ver no Google Flights →</a>
          </div>
        </td></tr>
      </table>
    </td></tr>"""


def formatar_alertas_html(itens: list[dict], aviso_topo: str = "") -> str:
    cartoes = "".join(_cartao_html(item) for item in itens)
    faixa = (
        f'<tr><td style="padding:0 0 16px 0;"><div style="background:#fef3c7;color:#92400e;font-size:13px;'
        f'padding:10px 14px;border-radius:8px;">{escape(aviso_topo)}</div></td></tr>'
        if aviso_topo
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"></head>
<body style="margin:0;padding:0;background:#eef1f5;font-family:Arial,Helvetica,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f5;">
    <tr><td align="center" style="padding:20px 10px;">
      <table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;">
        <tr><td style="background:{AZUL};border-radius:12px 12px 0 0;padding:24px 22px;">
          <div style="font-size:26px;font-weight:bold;color:#ffffff;">✈️ ALERTA DE PASSAGEM</div>
          <div style="font-size:14px;color:#dbeafe;margin-top:4px;">
            Saindo de {ORIGEM} · viagem de ~{DURACAO_DIAS} dias · preços por pessoa, ida e volta · meta: {brl(TETO_VOO_BRL)}
          </div>
        </td></tr>
        <tr><td style="height:16px;"></td></tr>
        {faixa}
        {cartoes}
        <tr><td style="font-size:12px;color:{CINZA};text-align:center;padding:8px 0 0 0;">
          Agente Monitor de Viagens · preços do Google Flights, sujeitos a mudança a qualquer momento.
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
