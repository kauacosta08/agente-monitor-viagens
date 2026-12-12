✈️🚢 Agente Monitor de Viagens & Cruzeiros (IA + Python)

Objetivo: Criar um agente autônomo em Python que monitora preços de passagens aéreas e cruzeiros para novembro/dezembro de 2027, duas vezes ao dia, compara com o histórico e envia um e-mail sempre que encontrar uma oferta dentro das metas definidas.

🛠️ Stack Tecnológica (100% Gratuita)

Linguagem: Python 3.11+
Notificações: E-mail via SMTP do Gmail (senha de app)
Inteligência Artificial (plano B de extração): Google Gemini API (gemini-3.5-flash-lite, plano gratuito; o gemini-2.5-flash não aceita mais contas novas). Só lê o texto da página de cruzeiro quando a leitura direta do preço falha. A comparação com metas e histórico é feita em Python.
Busca de Voos (busca principal, saindo de FLN): SerpApi, Google Flights (plano gratuito: 250 buscas/mês), filtrando LATAM, Delta e American
Termômetro de Voos (varredura diária): Travelpayouts / Aviasales Data API (gratuita, com token). Só guarda preços pesquisados nas últimas 48 h e quase não tem dados de FLN, então é consultado a partir de GRU. Quando aparece tarifa barata para a Flórida, o agente confirma o preço saindo de FLN no SerpApi.
Busca de Cruzeiros: roteiros de MSC, Royal Caribbean e NCL na revendedora The Cruise Web (HTML simples, listados pelo sitemap; preço em USD por pessoa com taxas incluídas, o robots.txt permite a leitura). Os sites oficiais não servem: a MSC Brasil bloqueia robôs (HTTP 401) e as buscas das três dependem de JavaScript.
Câmbio: API gratuita de cotação (a definir). Uma função converte qualquer preço em USD (ou outra moeda) para BRL pela cotação do dia, e o e-mail mostra o valor original e o convertido.
Memória / Histórico: Arquivo local historico.json versionado no Git
Automação na Nuvem (Agendador): GitHub Actions (Cron Job 2x ao dia), repositório público

🎯 Regras de Negócio & Metas de Alerta

1. Passagens Aéreas

Origem: FLN (Florianópolis)
Destinos prioritários: MIA (Miami), MCO (Orlando), FLL (Fort Lauderdale) ou TPA (Tampa)
Companhias aéreas de interesse: LATAM, Delta e American Airlines (o agente filtra os resultados por essas companhias)
Período de ida: de 15/11/2027 até 10/12/2027 (depois disso entra Natal/Réveillon e os preços disparam)
Duração total da viagem: ~18 dias
Passageiros: 3 adultos + 1 adolescente de 14 anos (nos voos internacionais, 12+ costuma pagar tarifa adulta, então a busca usa 4 passageiros; confirmar na prática)
Teto de Preço Alvo: Abaixo de R$ 4.000,00 por pessoa, ida e volta (equivale a R$ 2.000,00 por trecho)
Regra de promoção: Avisar sempre que o preço cair mais de 15% em relação à média histórica salva, mesmo que o preço continue acima do teto.

2. Cruzeiros

Portos de saída: Miami (FL), Port Canaveral (FL) ou Fort Lauderdale (FL)
Duração: 6 a 7 noites
Companhias de interesse: MSC Cruzeiros, Royal Caribbean e Norwegian (NCL)
Período desejado: embarque de 15/11/2027 até 10/12/2027, encaixando na viagem de ~18 dias
Tipo de cabine: Externa (varanda não é obrigatória), para 4 pessoas (3 adultos + 1 adolescente de 14 anos). Verificar se o preço por pessoa muda com a ocupação da cabine.
Teto de Preço Alvo: depende do navio (decidido em 11/12/2026, porque R$ 3.500 é ótimo num navio novo como o MSC World America, mas não no Seashore): navios novos até R$ 3.600, modernos (Seashore, Seaside, Oasis, Harmony...) até R$ 3.000, mais antigos até R$ 2.500, por pessoa, com taxas inclusas. As listas de navios por categoria ficam em config.py (NAVIOS_NOVOS, NAVIOS_ANTIGOS; o resto é "moderno") e podem ser ajustadas. O R$ 3.600 original veio da Black Friday da MSC (6 noites no MSC Seashore por menos de R$ 3.000). A regra dos 15% de queda continua igual para todos os navios.
Limite do dado: o preço lido é o "a partir de" do roteiro, o menor entre todas as saídas (2027 e 2028), em geral da cabine interna. O e-mail avisa isso e leva ao site para confirmar a data e a cabine externa. A janela de embarque aceita 3 dias de tolerância (12/11 a 13/12).
Regra de promoção: Avisar sempre que o preço cair mais de 15% em relação à média histórica salva, ou quando a companhia lançar uma promoção, mesmo que o preço continue acima do teto.

3. Como o agente trata os resultados

Sem tarifas encontradas para a data: não é erro. O e-mail informa que a data ainda não tem oferta publicada (comum para 2027).
Candidato a alerta: só é enviado e-mail depois de confirmado no SerpApi, com a origem FLN.
Limite de buscas: no máximo 3 consultas ao SerpApi por execução (2 execuções/dia = cerca de 180 por mês, dentro do limite de 250). As combinações de rota e datas são consultadas em rodízio ao longo dos dias.
Teste em 09/12/2026: o Travelpayouts devolveu 0 ofertas para FLN → MIA/MCO/FLL/TPA em nov/dez de 2027 (e em outros meses de 2027). Para GRU → MIA/MCO há 1 a 2 ofertas por mês, ou nenhuma.

📝 Checklist de Preparação (fazer antes de começar a Fase 1)

[x] Conta Google com verificação em 2 etapas ativa (para gerar a senha de app do Gmail)
[x] Conta no Google AI Studio (chave do Gemini)
[x] Conta no Travelpayouts, com o programa Aviasales conectado (token da API)
[x] Conta no SerpApi (chave da API)
[x] Conta no GitHub e o nome do repositório definido
[x] Python 3.11+ e Git instalados no computador

🗺️ Roadmap de Desenvolvimento (Passo a Passo)

✅ Fase 0: Planejamento e Estrutura Inicial (Concluída)

[x] Criar pasta agente-monitor-viagens no computador
[x] Abrir no VS Code e criar o arquivo PLANO.md
[x] Preencher as rotas, datas e preços-alvo

📧 Fase 1: Conexão com E-mail

[x] Ativar a verificação em 2 etapas na conta Google e gerar uma "senha de app"
[x] Salvar EMAIL_USER, EMAIL_APP_PASSWORD e EMAIL_TO em um arquivo .env (nunca subir senhas no GitHub!)
[x] Criar um script scripts/teste_email.py que envia "Olá! Agente online." para o seu e-mail (enviado com sucesso em 09/12/2026)

🧠 Fase 2: Extração com Google Gemini API

[x] Gerar uma chave gratuita no Google AI Studio
[x] Criar uma função que envia o texto de uma página de cruzeiro ao Gemini e recebe JSON com o preço por pessoa (cruzeiros.py, plano B quando a leitura direta falha)
[x] Validar o retorno: com o preço no texto devolveu 529,0; com o preço escondido devolveu vazio (10/12/2026)

🔍 Fase 3: Coleta de Dados Reais + Memória

[x] Criar conta no Travelpayouts e obter o token da API (testado: funciona, 09/12/2026)
[x] Criar conta gratuita no SerpApi e pegar a chave
[x] Testar a busca de FLN no SerpApi (Google Flights): a chave funciona. Em 09/12/2026, FLN → MCO em 20/11 a 08/12/2027 ainda não retornou nenhum voo (venda ainda não aberta); em 10 a 28/07/2027 retornou 12 voos, de R$ 6.406 a R$ 10.667 por pessoa. O agente precisa detectar quando as datas-alvo começam a ter tarifa.
[x] Criar o módulo de voos: busca em rodízio no SerpApi (Google Flights) para FLN → MIA/MCO/FLL/TPA, com ida entre 15/11 e 10/12/2027 (de 5 em 5 dias) e volta 18 dias depois, filtrando LATAM, Delta e American (voos.py, 10/12/2026)
[x] Criar o módulo termômetro: varredura no Travelpayouts (prices_for_dates) saindo de GRU para MIA/MCO/FLL/TPA, que indica quando vale gastar uma consulta no SerpApi (voos.py)
[x] Criar as regras de alerta (abaixo do teto, queda de 15%, datas abertas) com testes: regras.py e test_regras.py
[x] Criar o módulo de cruzeiros (cruzeiros.py): lista os roteiros de 6-7 noites de MSC, Royal Caribbean e NCL saindo de Miami, Port Canaveral ou Fort Lauderdale pelo sitemap (125 roteiros), lê preço e datas de saída e guarda no histórico em USD
[x] Criar a função de câmbio: converte USD para BRL pela cotação do dia (AwesomeAPI)
[x] Testar os cruzeiros com dados reais: 28 roteiros com saída na janela e 7 abaixo da meta, o mais barato MSC Grandiosa (7 noites, Port Canaveral) a partir de R$ 2.209 (10/12/2026)
[x] Segunda fonte de cruzeiros: 123 Cruzeiros (só páginas /f-... pelo sitemap, nunca a busca; preço por saída em USD; cache no historico.json, chave "f123"). Testado na nuvem em 10/12/2026: 291 saídas listadas, 60 lidas por execução, 0 falhas. Em 11/12/2026 o sitemap já tinha 971 saídas (o site vai publicando mais), então o lote subiu para 100 por execução (cadastro completo em ~3 dias) e páginas de portos fora da lista (ex.: Pointe-à-Pitre) são descartadas de uma vez, sem contar como falha. Primeiros alertas reais: MSC Seashore 14/11/2027 (US$ 500) e 05/12/2027 (US$ 632), conferidos com o The Cruise Web.
[x] Meta de preço do cruzeiro por categoria do navio (novo R$ 3.600, moderno R$ 3.000, antigo R$ 2.500), decidida em 11/12/2026
[x] Resumo semanal por e-mail (resumo.py): todo domingo de manhã (horário de Brasília), com os 6 cruzeiros mais bem posicionados em relação à meta, a variação desde o resumo anterior e a situação dos voos. Só lê o historico.json (não gasta busca). Se o e-mail falhar, a rodada seguinte tenta de novo; o teste local é `python main.py --dry-run --sem-voos --resumo-agora`.
[x] README.md para quem abrir o repositório (portfólio)
[x] Confirmar que o GitHub Actions consegue ler o site da revendedora (execução na nuvem, 10/12/2026). Lição: a AwesomeAPI de câmbio devolve 429 para os servidores do GitHub, então o câmbio tem 3 fontes (AwesomeAPI, Frankfurter, ExchangeRate-API) e usa a última cotação salva se todas falharem.
[x] Criar o arquivo historico.json para salvar o menor preço já encontrado por rota e evitar alertas repetidos (historico.py; o arquivo é criado na primeira execução real)
[x] Criar o módulo de e-mail que envia o resumo das ofertas encontradas (notificacao.py)
[x] Criar o main.py que junta tudo (python main.py; com --dry-run não grava nem envia). Verificado em 10/12/2026: 3 consultas ao SerpApi, sem alertas, pois as datas de 2027 ainda não têm tarifa.

☁️ Fase 4: Automação 24/7 no GitHub Actions

[x] Criar o repositório público no GitHub e subir o projeto (sem o .env): https://github.com/kauacosta08/agente-monitor-viagens (10/12/2026)
[x] Criar o .gitignore para bloquear o .env
[x] Configurar os Secrets no GitHub: EMAIL_USER, EMAIL_APP_PASSWORD, EMAIL_TO, TRAVELPAYOUTS_API_KEY, SERPAPI_API_KEY (falta o GEMINI_API_KEY, quando começarmos os cruzeiros)
[x] Criar o workflow .github/workflows/monitor.yml com cron "0 12 * * *" e "0 0 * * *" (UTC, equivale a 09:00 e 21:00 de Brasília; pode haver atraso de alguns minutos)
[x] Dar permissão de escrita no workflow (permissions: contents: write) para salvar o historico.json
[x] Testar uma execução manual na nuvem (aba Actions > Run workflow): funcionou em 16 s e o histórico foi gravado de volta (10/12/2026)

🔧 Fase 5: Observação e Ajustes

[ ] Deixar rodar por 1 semana e revisar os alertas recebidos
[ ] Ajustar os tetos de preço e o critério de queda de 15%, se necessário

📁 Estrutura de Pastas Planejada

agente-monitor-viagens/
├── .github/
│   └── workflows/
│       └── monitor.yml        # Agendador automático na nuvem
├── .env                       # Chaves secretas locais (ignorado no Git)
├── .gitignore                 # Garante que o .env não vá para o GitHub
├── PLANO.md                   # Este documento de planejamento
├── README.md                  # Apresentação profissional para o portfólio
├── requirements.txt           # Bibliotecas Python necessárias
├── historico.json             # Memória dos preços já encontrados (público, pois o repo é público)
├── main.py                    # Código principal do agente (orquestra tudo)
├── config.py                  # Rotas, datas, metas e limites (ajuste aqui)
├── voos.py                    # Coleta de voos: SerpApi (principal) e Travelpayouts (termômetro)
├── cruzeiros.py               # Coleta de cruzeiros (sitemap, preço, datas, câmbio, Gemini como plano B)
├── regras.py                  # Quando um preço merece alerta (sem rede)
├── historico.py               # Lê e grava o historico.json
├── notificacao.py             # Texto dos alertas e envio de e-mail
├── test_regras.py             # Testes das regras de voos (o GitHub roda a cada execução)
├── cruzeiros123.py            # Segunda fonte de cruzeiros: 123 Cruzeiros (preço por saída)
├── test_cruzeiros.py          # Testes offline dos cruzeiros (o GitHub roda a cada execução)
├── test_cruzeiros123.py       # Testes offline do 123 Cruzeiros (o GitHub roda a cada execução)
├── resumo.py                  # Resumo semanal (domingo): lê só o historico.json
├── test_resumo.py             # Testes offline do resumo semanal
└── scripts/
    ├── teste_email.py         # Testa só o envio de e-mail (diagnóstico da senha de app)
    └── teste_email_voos.py    # Envia e-mail de teste com preços reais (gasta 3 buscas do SerpApi)
