# Radar de Preços

Todo dia um robô visita os sites dos seus concorrentes, registra os preços e avisa no WhatsApp ou no Telegram quando alguém baixa o preço, sem planilha e sem conferir loja por loja.

**Painel ao vivo:** https://gasouma.github.io/radar-de-precos/

![Demonstração do Radar de Preços](docs/assets/demo.gif)

## O que ele faz

- Avisa no celular quando um concorrente baixa o preço acima do limite que você definiu, com o link do produto.
- Guarda o histórico de cada produto, para você ver se foi promoção passageira ou mudança de patamar.
- Mostra tudo num painel simples: preço de hoje, variação, mínimo, máximo, média e gráfico por produto.
- Roda sozinho todos os dias, sem servidor para manter e sem ninguém precisar lembrar de conferir.

## Como funciona

```mermaid
flowchart LR
    A["GitHub Actions<br/>(agendado, 1x por dia)"] --> B["Coletor Python"]
    B --> C["data/historico.csv"]
    C --> D["docs/data/precos.json"]
    D --> E["Painel no GitHub Pages"]
    B -. queda acima do limite .-> F["Alerta no WhatsApp / Telegram"]
```

1. O GitHub Actions executa o coletor todos os dias às 12:00 UTC (9h em Brasília). Também dá para disparar na mão, pela aba Actions.
2. O coletor consulta o `robots.txt` de cada site, abre a página do produto e extrai o preço.
3. O preço entra no histórico (`data/historico.csv`) e o coletor gera o `docs/data/precos.json`.
4. O painel em `docs/` lê esse JSON. Se a queda passou do limite, sai uma mensagem no WhatsApp e/ou no Telegram.
5. O próprio workflow grava os dados novos no repositório, só quando algo mudou.

## Custo de operação

**R$ 0/mês.** O GitHub Actions é gratuito em repositório público e o GitHub Pages também. Não há servidor, banco de dados nem mensalidade de ferramenta.

## Rodar localmente

Pré-requisito: Python 3.10 ou mais novo, no Windows.

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m monitor
```

O último comando coleta os preços, atualiza `data/historico.csv` e gera `docs/data/precos.json`.

Para ver o painel com histórico, gere dados de demonstração (30 dias, simulados a partir do preço real de hoje):

```powershell
.venv\Scripts\python -m monitor --seed-demo 30
```

Para abrir o painel no navegador:

```powershell
.venv\Scripts\python -m http.server -d docs 8000
```

Depois acesse http://localhost:8000. O painel precisa de um servidor, não abre com duplo clique no `index.html`.

## Adaptar para o seu negócio

Tudo fica em `config/produtos.json`. Para monitorar um produto novo, acrescente um item na lista `produtos`:

```json
{
  "id": "camiseta-basica-preta",
  "nome": "Camiseta básica preta",
  "loja": "Loja Concorrente",
  "url": "https://www.lojaconcorrente.com.br/camiseta-basica-preta",
  "seletor_preco": "span.preco-atual",
  "moeda": "BRL",
  "limite_alerta_pct": 5
}
```

| Campo | O que é |
|---|---|
| `id` | Identificador único, sem espaços. Liga o produto ao histórico. |
| `nome`, `loja` | Como aparecem no painel e no alerta. |
| `url` | Página do produto. |
| `seletor_preco` | Seletor CSS do elemento que contém o preço. |
| `moeda` | Código da moeda (`BRL`, `USD`, `GBP`). |
| `limite_alerta_pct` | Queda mínima, em %, para disparar alerta. Com `5`, uma queda de 5% ou mais avisa. |

**Como achar o seletor:** abra a página do produto, clique com o botão direito no preço, escolha Inspecionar e copie o seletor CSS do elemento. Preços como `R$ 1.299,90`, `$1,099.99` e `£51.77` são lidos corretamente.

**Adaptadores:** o seletor CSS define onde está o preço. O adaptador define como a página é obtida. O padrão (`"adaptador": "requests"`, no bloco `config`) baixa o HTML direto, o que serve para a maioria das lojas. Para lojas que publicam dados estruturados (JSON-LD do schema.org, comum em Shopify, VTEX e Nuvemshop), use `"adaptador": "jsonld"` no produto: ele lê o preço direto desses dados e, se não achar, usa o `seletor_preco`. O código aceita outros adaptadores (por exemplo, um com navegador) sem mexer no resto do sistema.

Outros ajustes no bloco `config`: `atraso_segundos` (pausa entre requisições, mínimo de 2 s), `timeout_segundos` e `user_agent`.

## Alertas no WhatsApp

O envio usa o [CallMeBot](https://www.callmebot.com/blog/free-api-whatsapp-messages/), gratuito para uso pessoal.

1. Siga a página do CallMeBot: salve o número do bot nos contatos e envie a mensagem de ativação pelo WhatsApp. O bot responde com a sua **apikey**.
2. Cadastre os secrets em Settings > Secrets and variables > Actions: `CALLMEBOT_PHONE` (seu número com DDI, ex.: `+5511999999999`) e `CALLMEBOT_APIKEY`.
3. Rode Actions > **Testar alerta** > Run workflow para receber uma mensagem de teste.

Para clientes, a versão de produção usa a API oficial do WhatsApp (Meta Cloud API).

## Alertas no Telegram

1. No Telegram, abra uma conversa com o **@BotFather**, envie `/newbot` e siga as perguntas. Ele devolve o **token** do bot.
2. Abra uma conversa com o seu bot novo e envie qualquer mensagem (ex.: "oi").
3. No navegador, acesse `https://api.telegram.org/botSEU_TOKEN/getUpdates`. Procure `"chat":{"id":...}`: esse número é o **chat id**.
4. No repositório do GitHub, vá em **Settings > Secrets and variables > Actions > New repository secret** e crie dois secrets:
   - `TELEGRAM_BOT_TOKEN`: o token do passo 1.
   - `TELEGRAM_CHAT_ID`: o número do passo 3.

Sem os secrets, o coletor funciona normalmente e só deixa de enviar o aviso. O token nunca fica no código nem aparece nos logs.

A mensagem chega assim:

```
Queda de preço: Camiseta básica preta (Loja Concorrente)
BRL 59.90 -> 52.90 (-11.69%)
https://www.lojaconcorrente.com.br/camiseta-basica-preta
```

## Publicar no GitHub Pages

1. Crie um repositório público no GitHub e envie o projeto.
2. Vá em **Settings > Pages**. Em **Build and deployment**, escolha **Source: Deploy from a branch**, branch `main`, pasta `/docs`, e clique em Save.
3. Vá em **Settings > Actions > General > Workflow permissions**, marque **Read and write permissions** e salve. Sem isso, o workflow não consegue gravar os preços novos.
4. Na aba **Actions**, abra "Coleta de preços" e clique em **Run workflow** para a primeira coleta.
5. Em alguns minutos o painel estará em `https://gasouma.github.io/radar-de-precos/`.

Antes de publicar, preencha seu contato em `docs/assets/app.js` (objeto `CONTATO`, no topo do arquivo).

## Boas práticas e limites

- **Respeita o `robots.txt`.** Se o site não permite a coleta, o produto é pulado e marcado como bloqueado.
- **Não sobrecarrega o site.** Há pausa de pelo menos 2 segundos entre requisições e uma coleta por dia.
- **Só use em sites que permitem a coleta.** Confira os termos de uso antes de monitorar uma loja.
- **Dados de demonstração são marcados como simulados.** O modo `--seed-demo` gera histórico fictício a partir do preço real, com status `simulado`, e o painel exibe um aviso. Alertas nunca são calculados em cima de dado simulado.
- **Falha de um produto não derruba os outros.** Seletor quebrado ou site fora do ar ficam registrados no histórico com o motivo.
- **Sites com proteção anti-bot** (Cloudflare, captchas, preço carregado por JavaScript) exigem um adaptador com navegador real. Isso não vem pronto e é orçado à parte.

## Contrate

Adapto este monitor para o seu nicho: suas lojas, seus produtos, seus limites de alerta.
Avisos por Telegram, WhatsApp ou e-mail. Contato: SEU-EMAIL-OU-WHATSAPP-AQUI.

## Estrutura de pastas

```
monitor-precos/
├── .github/workflows/coleta.yml   # agendamento diário no GitHub Actions
├── config/produtos.json           # produtos e configurações
├── monitor/                       # código do coletor (Python)
│   ├── __main__.py                # ponto de entrada
│   ├── coleta.py                  # robots.txt, extração de preço
│   ├── adaptadores.py             # como a página é obtida
│   ├── alertas.py                 # envio ao WhatsApp (CallMeBot) e ao Telegram
│   ├── historico.py               # leitura e gravação do CSV
│   ├── relatorio.py               # geração do precos.json
│   ├── precos.py                  # conversão de texto em preço
│   └── demo.py                    # histórico simulado
├── data/historico.csv             # histórico de preços
├── docs/                          # painel publicado no GitHub Pages
│   ├── index.html
│   ├── assets/                    # app.js, style.css, preview.png
│   └── data/precos.json
├── tests/test_monitor.py
└── requirements.txt
```

Para rodar os testes: `.venv\Scripts\python -m pytest`

## Licença

Todos os direitos reservados. O código está público só para avaliação do trabalho; copiar ou reutilizar exige autorização. Veja o arquivo [LICENSE](LICENSE).
