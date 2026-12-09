# Agente Monitor de Viagens & Cruzeiros

Leia o PLANO.md antes de qualquer coisa: ele tem as metas, a stack e o roadmap por fases com checkboxes.

## Como trabalhar neste projeto
- O usuário fala português (Brasil). Responda e comente o código em português.
- O usuário está aprendendo: explique cada passo de forma simples e avance fase por fase.
- Ao concluir uma etapa, marque o checkbox no PLANO.md. Decisões novas devem ser registradas no PLANO.md.
- Nunca grave senhas, tokens ou chaves em arquivos versionados. Segredos ficam no .env (ignorado pelo Git) e nos Secrets do GitHub.
- O repositório será público: o historico.json também ficará visível.

## Decisões já tomadas (resumo)
- Notificação por e-mail (SMTP do Gmail, senha de app), não Telegram.
- Voos: Travelpayouts para varredura diária e SerpApi (máx. 3 consultas por execução) para confirmar candidatos. A Amadeus Self-Service foi descontinuada.
- Gemini só extrai dados de páginas de cruzeiro; a comparação com metas e histórico é em Python.
- Preços em USD são convertidos para BRL pela cotação do dia.
- Travelpayouts quase não tem dados de FLN (só preços pesquisados nas últimas 48 h), então serve de termômetro saindo de GRU. A busca principal de FLN é no SerpApi.
- Google Flights ainda não vende nov/dez de 2027 (testado em 09/12/2026): o agente trata "sem tarifa" como normal e avisa quando as datas abrirem.

## Nuvem
- Repositório: https://github.com/kauacosta08/agente-monitor-viagens (público). O workflow roda às 09:00 e 21:00 de Brasília e também manualmente (aba Actions).
- Ferramentas instaladas no PC: Git e GitHub CLI (gh, em C:\Program Files\GitHub CLI\gh.exe), com login de kauacosta08.
- O bot do workflow grava o historico.json no repositório a cada execução: antes de dar git push local, faça git pull --rebase.
- Secrets do GitHub são enviados a partir do .env com gh secret set (nunca mostre os valores).

## Código
- Metas, datas e limites ficam em config.py. Regras de alerta em regras.py (com test_regras.py).
- Variáveis do .env: EMAIL_USER, EMAIL_APP_PASSWORD, EMAIL_TO, TRAVELPAYOUTS_API_KEY, SERPAPI_API_KEY, GEMINI_API_KEY.
- Rodar: .\.venv\Scripts\python.exe main.py --dry-run (não grava nem envia e-mail).
- scripts/ tem testes avulsos: teste_email.py (só e-mail) e teste_email_voos.py (e-mail com preços reais, gasta 3 buscas).
- O SerpApi grátis tem 250 buscas/mês: não rode main.py sem --dry-run à toa e evite testes que consumam muitas buscas.
