# rss-digest

Lê os feeds de `feeds.json` todo dia às 05:02 (Brasília) pelo GitHub Actions e grava em `data/latest.json` os itens novos desde a execução anterior. O resumo diário do Claude, às 05:36, lê esse arquivo.

- `feeds.json`: lista de feeds (categoria, nome, URL). Para incluir ou tirar um feed, edite este arquivo.
- `fetch_feeds.py`: script de leitura (feedparser).
- `priority.py`: dá a cada item um nível de prioridade, sem LLM: 1 = economia, macro, empresas e bancos centrais; 2 = geopolítica e política; 3 = outras (crime, clima, curiosidades). Usa a pasta do feed e listas de palavras-chave em português e inglês. Também roda sozinho: `python3 priority.py itens.json`.
- `data/latest.json`: itens novos da última execução, status de cada feed e lista dos que falharam.
- `data/seen.json`: links já vistos, para não repetir itens de um dia para o outro.

Para rodar fora do horário: aba **Actions** → **Ler feeds RSS** → **Run workflow**.
