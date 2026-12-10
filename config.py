"""Configurações do agente: rotas, datas, metas e limites. Ajuste aqui, não no código."""

from pathlib import Path

PASTA = Path(__file__).parent
ARQUIVO_HISTORICO = PASTA / "historico.json"

# --- Voos -------------------------------------------------------------
ORIGEM = "FLN"
DESTINOS = ["MIA", "MCO", "FLL", "TPA"]
NOMES_DESTINOS = {
    "MIA": "Miami",
    "MCO": "Orlando",
    "FLL": "Fort Lauderdale",
    "TPA": "Tampa",
}
PASSAGEIROS = 4  # 3 adultos + 1 adolescente (usado só para o total aproximado no e-mail)

# Datas de ida monitoradas (de 15/11 a 10/12/2027, de 5 em 5 dias).
DATAS_IDA = [
    "2027-11-15",
    "2027-11-20",
    "2027-11-25",
    "2027-11-30",
    "2027-12-05",
    "2027-12-10",
]
DURACAO_DIAS = 18  # a volta é a ida + 18 dias

# Companhias de interesse (comparação pelo nome, sem diferenciar maiúsculas).
COMPANHIAS = ("latam", "delta", "american")
CODIGOS_COMPANHIAS = {"LA", "JJ", "DL", "AA"}  # usado só no termômetro (Travelpayouts)

# Metas
TETO_VOO_BRL = 4000  # por pessoa, ida e volta
QUEDA_PROMO = 0.15  # queda de 15% sobre a média histórica
MIN_HISTORICO = 3  # nº mínimo de observações antes de calcular a média
MELHORIA_MINIMA = 0.03  # só repete o alerta se o preço cair 3% além do último alerta

# SerpApi: o plano gratuito tem 250 buscas/mês.
# 3 por execução x 2 execuções/dia = ~180 por mês.
CONSULTAS_SERPAPI_POR_EXECUCAO = 3

# --- Cruzeiros --------------------------------------------------------
# Fonte: roteiros da revendedora The Cruise Web (HTML simples, preços em USD por pessoa,
# ocupação dupla, taxas incluídas). O preço "a partir de" é o menor entre todas as saídas
# do roteiro e costuma ser o da cabine mais barata (em geral, interna).
TETO_CRUZEIRO_BRL = 3600  # por pessoa, com taxas
NOITES_CRUZEIRO = (6, 7)
LINHAS_CRUZEIRO = {  # trecho da URL -> nome para o e-mail
    "msc-cruises": "MSC",
    "royal-caribbean-international": "Royal Caribbean",
    "norwegian-cruise-line": "Norwegian (NCL)",
}
PORTOS_CRUZEIRO = {  # trecho da URL -> nome para o e-mail
    "miami-florida": "Miami",
    "port-canaveral-florida": "Port Canaveral",
    "fort-lauderdale-florida": "Fort Lauderdale",
}
JANELA_CRUZEIRO = ("2027-11-15", "2027-12-10")  # data de embarque
TOLERANCIA_DIAS_CRUZEIRO = 3  # aceita saídas até 3 dias fora da janela (ex.: 14/11 e 12/12)
MAX_CARTOES_CRUZEIRO = 8  # roteiros além disso vão numa lista resumida no fim do e-mail
DIAS_IGNORAR_ROTEIRO = 7  # roteiro sem saída na janela só é consultado de novo depois disso
SITEMAP_CRUZEIROS = "https://cruiseweb.com/cruises-sitemap.xml"
# Segunda fonte: 123 Cruzeiros (uma página por saída, com data e preço da cabine interna, em USD).
# O robots.txt proíbe a busca (/search?), mas permite as páginas /f-... e publica o sitemap.
SITEMAP_123 = "https://www.123cruzeiros.com.br/sitemaps/br/sitemap-produtos.xml"
LOTE_NOVAS_123 = 60  # páginas novas lidas por execução (cada uma pesa ~1 MB; lidas uma vez só)
TENTATIVAS_123 = 3  # depois de 3 falhas seguidas a página é abandonada
GEMINI_MODELO = "gemini-3.5-flash-lite"  # só entra se a leitura direta do preço falhar

# --- Termômetro (Travelpayouts) ---------------------------------------
ORIGEM_TERMOMETRO = "GRU"
MESES_TERMOMETRO = ["2027-11", "2027-12"]
TETO_TERMOMETRO_BRL = 4500  # preço saindo de GRU que justifica gastar uma busca no SerpApi
JANELA_IDA = ("2027-11-15", "2027-12-10")
DURACAO_MIN_DIAS = 10
DURACAO_MAX_DIAS = 25
