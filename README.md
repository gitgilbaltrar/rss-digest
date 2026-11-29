# rss-digest

Lê os feeds de `feeds.json` todo dia às 05:40 (Brasília) pelo GitHub Actions e grava em `data/latest.json` os itens novos desde a execução anterior. O resumo diário do Claude, às 06:36, lê esse arquivo.

- `feeds.json`: lista de feeds (categoria, nome, URL). Para incluir ou tirar um feed, edite este arquivo.
- `fetch_feeds.py`: script de leitura (feedparser).
- `data/latest.json`: itens novos da última execução, status de cada feed e lista dos que falharam.
- `data/seen.json`: links já vistos, para não repetir itens de um dia para o outro.

Para rodar fora do horário: aba **Actions** → **Ler feeds RSS** → **Run workflow**.
