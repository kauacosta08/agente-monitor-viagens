"""Teste da Fase 1: envia um e-mail "Olá! Agente online." usando o SMTP do Gmail."""

import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv

SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465  # conexão SSL
RAIZ = Path(__file__).resolve().parent.parent  # pasta do projeto, onde fica o .env


def main() -> int:
    load_dotenv(RAIZ / ".env")

    usuario = os.getenv("EMAIL_USER")
    senha = os.getenv("EMAIL_APP_PASSWORD")
    destino = os.getenv("EMAIL_TO")

    faltando = [
        nome
        for nome, valor in [
            ("EMAIL_USER", usuario),
            ("EMAIL_APP_PASSWORD", senha),
            ("EMAIL_TO", destino),
        ]
        if not valor
    ]
    if faltando:
        print(f"Faltam variáveis no arquivo .env: {', '.join(faltando)}")
        return 1

    mensagem = EmailMessage()
    mensagem["Subject"] = "✈️ Agente Monitor de Viagens: teste"
    mensagem["From"] = usuario
    mensagem["To"] = destino
    mensagem.set_content("Olá! Agente online.")

    try:
        with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as servidor:
            servidor.login(usuario, senha.replace(" ", ""))
            servidor.send_message(mensagem)
    except smtplib.SMTPAuthenticationError:
        print("Falha de login. Confira o e-mail e a senha de app (não use a senha normal do Gmail).")
        return 1
    except OSError as erro:
        print(f"Falha de conexão com o Gmail: {erro}")
        return 1

    print(f"E-mail enviado para {destino}. Verifique a caixa de entrada (e o spam).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
