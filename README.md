# rss-digest

Lê os feeds de `feeds.json` todo dia às 04:17 (Brasília) pelo GitHub Actions e grava em `data/latest.json` os itens novos desde a execução anterior. O resumo diário do Claude, às 05:36, lê esse arquivo.

- `feeds.json`: lista de feeds (categoria, nome, URL). Para incluir ou tirar um feed, edite este arquivo.
- `fetch_feeds.py`: script de leitura (feedparser).
- `priority.py`: dá a cada item um tier pela pasta do feed, sem LLM nem palavras-chave: 1 = economia, finanças e política com efeito econômico (Notícias Global e Brasil, Substacks Global e Brasil, FED · FOMC, BACEN · Copom); 2 = geopolítica, energia e outros (Geop. Energy, OSINT, FX); "agenda" = EXCHANGE (só Agenda de trading); "leitura" = Acadêmicos (só "Vale a pena ler"); "triagem" = Sem pasta, BACEN · Geral, FED · Geral e pastas desconhecidas (o Claude promove a 1 ou 2, ou descarta). Também roda sozinho: `python3 priority.py itens.json`.
- `data/latest.json`: itens novos da última execução, status de cada feed e lista dos que falharam.
- `data/seen.json`: links já vistos, para não repetir itens de um dia para o outro.

Para rodar fora do horário: aba **Actions** → **Ler feeds RSS** → **Run workflow**.

## Envio ao Telegram

A tarefa diária do Claude grava o resumo em `outbox/resumo.md` num ramo novo `claude/resumo-<data-hora>`. O workflow **Enviar resumo ao Telegram** (`.github/workflows/telegram.yml`) roda a cada push nesses ramos, manda o texto pelo bot com `send_telegram.py` e apaga o ramo. O script converte o Markdown para o HTML do Telegram, divide em mensagens de até 4000 caracteres e, se o Telegram recusar a formatação de uma parte, reenvia essa parte como texto puro.

Configuração (uma vez):
- Em **Settings** → **Secrets and variables** → **Actions**, os secrets `TELEGRAM_BOT_TOKEN` (token do bot, dado pelo @BotFather) e `TELEGRAM_CHAT_ID` (seu ID numérico). Antes do primeiro envio, mande `/start` ao bot.
- Na tarefa agendada do Claude, este repositório precisa estar entre os repositórios da tarefa, para que ela possa gravar os ramos `claude/`.

Se um envio falhar, o ramo fica no repositório: aba **Actions** → a execução que falhou → **Re-run jobs**.

Como o repositório é público, os resumos ficam visíveis nos ramos até serem enviados e no histórico das execuções.
