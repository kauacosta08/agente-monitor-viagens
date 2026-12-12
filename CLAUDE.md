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
- Cruzeiros: lidos da revendedora The Cruise Web (sitemap + HTML simples, preço "a partir de" em USD por pessoa, taxas incluídas), convertidos para BRL. Meta por pessoa depende da categoria do navio (config.py): novo R$ 3.600, moderno R$ 3.000 (padrão para navio desconhecido), antigo R$ 2.500. Os sites oficiais não servem (MSC Brasil bloqueia robôs; buscas dependem de JavaScript).
- Segunda fonte de cruzeiros: 123 Cruzeiros, só as páginas /f-... pelo sitemap público (o robots.txt proíbe /search?, nunca automatize a busca). Preço por saída em USD, cabine interna na maioria. Cache em historico.json (chave "f123"): saída nova é lida uma vez, só as da janela são relidas.
- O workflow tem a opção sem_voos (aba Actions > Run workflow) para testar cruzeiros sem gastar buscas do SerpApi; localmente use --sem-voos.
- Gemini (modelo gemini-3.5-flash-lite; o 2.5-flash não aceita mais contas novas) é só o plano B quando o regex do preço falha. A comparação com metas e histórico é em Python.
- A queda de 15% dos cruzeiros compara preços em USD, para a variação do dólar não parecer promoção.
- Preços em USD são convertidos para BRL pela cotação do dia.
- Travelpayouts quase não tem dados de FLN (só preços pesquisados nas últimas 48 h), então serve de termômetro saindo de GRU. A busca principal de FLN é no SerpApi.
- Google Flights ainda não vende nov/dez de 2027 (testado em 09/12/2026): o agente trata "sem tarifa" como normal e avisa quando as datas abrirem.

- Resumo semanal por e-mail todo domingo (resumo.py; estado["resumo"] no historico.json guarda a data e os preços para mostrar a variação). Para testar: `python main.py --dry-run --sem-voos --resumo-agora`.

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
