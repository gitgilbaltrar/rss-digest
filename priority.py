#!/usr/bin/env python3
"""Classifica cada item pela pasta do feed, sem LLM e sem palavras-chave.

Valores de "tier":
  1          economia, finanças e política com efeito econômico (Destaques, primeiro)
  2          geopolítica, energia e outros assuntos (Destaques, depois do nível 1)
  "triagem"  sem nível fixo: o Claude lê cada item e o promove a 1 ou 2, ou descarta
  "leitura"  Acadêmicos: só alimenta "Vale a pena ler" (pesquisa e análise)
  "agenda"   EXCHANGE: só alimenta a Agenda de trading

Itens de busca levam a pasta que o Claude escolhe ao ler o conteúdo:
"Busca: nível 1" ou "Busca: nível 2". Pasta desconhecida vai para triagem.

Uso como programa: python3 priority.py entrada.json [saida.json]
A entrada é uma lista de itens (ou um objeto com a chave "items"), cada um com
"category" e, se houver, "feed" e "published". A saída recebe os campos
"tier" e "tier_reason" em cada item, ordenados por nível e depois por data.
"""
import json
import sys

TIER_BY_CATEGORY = {
    # Nível 1: economia, finanças e política com efeito econômico
    "Notícias Global": 1,
    "Notícias Brasil": 1,
    "Substacks Global": 1,
    "Substacks Brasil": 1,
    "FED · FOMC / Política Monetária": 1,
    "BACEN · Copom": 1,
    "Busca: nível 1": 1,
    # Nível 2: geopolítica, energia e outros assuntos
    "Geop. Energy": 2,
    "OSINT": 2,
    "FX": 2,
    "Busca: nível 2": 2,
    # Fora dos Destaques
    "EXCHANGE": "agenda",
    "Acadêmicos": "leitura",
    # Triadas pelo Claude
    "Sem pasta": "triagem",
    "BACEN · Geral": "triagem",
    "FED · Geral": "triagem",
}
UNKNOWN_CATEGORY = "triagem"

# Ordem de saída e de contagem.
TIERS = (1, 2, "triagem", "leitura", "agenda")
_ORDER = {t: n for n, t in enumerate(TIERS)}


def classify(item):
    """Devolve (tier, motivo) a partir da pasta (category) do item."""
    category = item.get("category") or "Sem pasta"
    if category in TIER_BY_CATEGORY:
        return TIER_BY_CATEGORY[category], f"pasta {category}"
    return UNKNOWN_CATEGORY, f"pasta desconhecida ({category})"


def annotate(items):
    """Acrescenta tier e tier_reason e ordena por tier e, dentro dele, do mais novo ao mais velho."""
    for item in items:
        item["tier"], item["tier_reason"] = classify(item)
    items.sort(key=lambda i: i.get("published") or "", reverse=True)
    items.sort(key=lambda i: _ORDER[i["tier"]])  # ordenação estável: mantém a ordem por data
    return items


def counts(items):
    return {str(t): sum(1 for i in items if i["tier"] == t) for t in TIERS}


def main():
    if len(sys.argv) < 2:
        sys.exit("uso: python3 priority.py entrada.json [saida.json]")
    with open(sys.argv[1], encoding="utf-8") as f:
        data = json.load(f)
    items = data["items"] if isinstance(data, dict) else data
    annotate(items)
    out = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1]
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    c = counts(items)
    print(f"nível 1: {c['1']}, nível 2: {c['2']}, triagem: {c['triagem']}, "
          f"leitura: {c['leitura']}, agenda: {c['agenda']}")


if __name__ == "__main__":
    main()
