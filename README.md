# ✈️🚢 Agente Monitor de Viagens

Um agente gratuito que **vigia preços de passagens aéreas e cruzeiros duas vezes por dia, sozinho, na nuvem**, e manda um e-mail quando aparece uma boa oferta. Nasceu de uma necessidade real: planejar uma viagem em família para a Flórida (voo + cruzeiro pelo Caribe) em nov/dez de 2027 sem ficar abrindo site todo dia.

> Projeto pessoal, feito passo a passo e com foco em aprender. O código e os comentários estão em português.

## O que ele faz

- **Cruzeiros** (MSC, Royal Caribbean e Norwegian, saindo de Miami, Port Canaveral e Fort Lauderdale): lê duas revendedoras, converte os preços de dólar para real pela cotação do dia e compara com uma **meta que depende da idade do navio** (R$ 3.500 é ótimo num navio novo, mas não num antigo).
- **Voos** (Florianópolis → Miami, Orlando, Fort Lauderdale e Tampa, ida e volta, ~18 dias): consulta o Google Flights e avisa quando as tarifas das datas desejadas abrirem. Ainda não existem tarifas para essas datas, e o agente trata isso como normal.
- **Alertas** por e-mail, em HTML com cara de oferta, quando o preço fica abaixo da meta **ou** cai 15% em relação à média histórica (promoção).
- **Resumo semanal** todo domingo, com os melhores preços em relação à meta, a variação desde o resumo anterior e a situação dos voos, mesmo sem nenhum alerta.
- **Aviso de falha**: se uma parte do agente quebrar (por exemplo, um site mudar de layout), ele manda um e-mail dizendo qual.

## Como funciona

```
GitHub Actions (cron: 09:00 e 21:00 de Brasília)
        │
        ▼
     main.py ──► voos.py ───────► SerpApi (Google Flights) + Travelpayouts (termômetro)
        │
        ├──────► cruzeiros.py ──► The Cruise Web (preço por roteiro, em USD)
        ├──────► cruzeiros123.py ► 123 Cruzeiros (preço por saída, em USD)
        │
        ├──────► regras.py ─────► decide se o preço merece alerta (metas, queda de 15%)
        ├──────► resumo.py ─────► resumo semanal (lê só o histórico)
        ├──────► notificacao.py ► e-mail HTML + texto (Gmail SMTP)
        └──────► historico.py ──► historico.json (a memória; o próprio workflow grava no repositório)
```

O robô do GitHub roda o agente, e o `historico.json` é gravado de volta no repositório a cada execução. Assim o agente "lembra" dos preços anteriores sem precisar de banco de dados nem de servidor.

### Regras de alerta

| Regra | Quando dispara |
|---|---|
| Abaixo da meta | Preço por pessoa abaixo do teto. Voo: R$ 4.000 ida e volta. Cruzeiro: R$ 3.600 (navio novo), R$ 3.000 (moderno) ou R$ 2.500 (antigo) |
| Queda de 15% | Preço 15% abaixo da média histórica (com pelo menos 3 observações), mesmo que acima da meta |
| Datas abertas | Voo: as tarifas de uma data que ainda não existiam apareceram |

Um alerta só se repete se o preço cair mais 3% desde o último aviso. A queda dos cruzeiros compara preços **em dólar**, para a variação do câmbio não parecer promoção.

Todas as metas, datas e limites ficam em [config.py](config.py).

## Decisões de projeto (e por quê)

- **Sem servidor e sem custo:** GitHub Actions (agendado) + e-mail do Gmail + planos gratuitos das APIs.
- **Regras em Python puro:** a comparação com metas e histórico não usa IA. O modelo Gemini é só o plano B para ler um preço quando o padrão normal falha.
- **Duas fontes para cruzeiros** (revendedoras, porque os sites oficiais bloqueiam robôs ou dependem de JavaScript). Elas divergem às vezes, então o e-mail mostra a segunda fonte como referência cruzada e trata cada alerta como uma pista a conferir no site oficial.
- **Orçamento de buscas:** o SerpApi grátis tem 250 buscas por mês. O agente faz no máximo 3 por execução, em rodízio entre destinos e datas, e usa o Travelpayouts (que não gasta cota) como termômetro.
- **Câmbio com reserva:** três fontes de cotação em sequência e, se todas falharem, a última cotação salva. Uma delas devolvia erro 429 para os servidores do GitHub, e isso derrubou a primeira execução na nuvem. Foi uma lição aprendida.
- **Leitura educada:** o agente respeita o `robots.txt` (nunca automatiza a busca do 123 Cruzeiros, só lê as páginas de cada saída listadas no sitemap público), identifica-se de forma honesta e lê cada saída nova uma única vez, guardando o resultado em cache.

## Como rodar

### 1. Preparar

```bash
git clone https://github.com/kauacosta08/agente-monitor-viagens.git
cd agente-monitor-viagens
python -m venv .venv
.venv\Scripts\activate          # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
```

### 2. Configurar os segredos

Copie `.env.example` para `.env` e preencha:

| Variável | Para que serve |
|---|---|
| `EMAIL_USER`, `EMAIL_APP_PASSWORD`, `EMAIL_TO` | Envio do e-mail pelo Gmail (precisa de verificação em 2 etapas e de uma *senha de app*) |
| `SERPAPI_API_KEY` | Busca de voos no Google Flights |
| `TRAVELPAYOUTS_API_KEY` | Termômetro de preços de voo |
| `GEMINI_API_KEY` | Plano B para ler preços de cruzeiro |

O `.env` está no `.gitignore`: **nunca** envie chaves ao GitHub.

### 3. Rodar

```bash
python main.py --dry-run --sem-voos     # testa os cruzeiros; não grava nada, não envia e-mail e não gasta buscas
python main.py --dry-run --sem-voos --resumo-agora   # mostra o resumo semanal
python main.py                          # execução normal (grava o histórico e envia e-mail se houver alerta)
```

### 4. Rodar na nuvem

1. Crie um repositório no GitHub e envie o código.
2. Em *Settings → Secrets and variables → Actions*, cadastre as mesmas variáveis do `.env`.
3. O workflow [.github/workflows/monitor.yml](.github/workflows/monitor.yml) já roda às 09:00 e 21:00 (Brasília) e também manualmente, na aba *Actions*. A opção `sem_voos` testa só os cruzeiros sem gastar buscas.

## Testes

Os testes não usam internet e rodam a cada execução do workflow, antes do agente:

```bash
python test_regras.py
python test_cruzeiros.py
python test_cruzeiros123.py
python test_resumo.py
```

## Estrutura

```
main.py             # orquestra a execução
config.py           # metas, datas, limites, listas de navios por categoria
regras.py           # regras de alerta (sem rede)
voos.py             # SerpApi (Google Flights) e Travelpayouts
cruzeiros.py        # fonte 1: The Cruise Web + câmbio
cruzeiros123.py     # fonte 2: 123 Cruzeiros (por saída, com cache)
resumo.py           # resumo semanal
notificacao.py      # e-mail (texto e HTML)
historico.py        # leitura e gravação do historico.json
test_*.py           # testes offline
scripts/            # testes avulsos de e-mail
PLANO.md            # plano, decisões e roadmap do projeto
```

## Limitações conhecidas

- Os preços de cruzeiro são o valor "a partir de" (em geral de cabine interna) e podem diferir do site oficial. Sempre confirme lá antes de comprar.
- O Google Flights ainda não vende voos para nov/dez de 2027, então ainda não há alertas de voo.
- O `historico.json` é público junto com o repositório.
- Os dados vêm de sites de terceiros. Se eles mudarem de layout, o agente avisa por e-mail, mas a leitura precisa de ajuste.

## Aviso

Projeto de uso pessoal e educacional. Não tem relação com as empresas citadas, e os preços exibidos não são uma oferta.
