#!/usr/bin/env python3
"""Classifica cada item em um nível de prioridade, sem LLM.

Nível 1: economia, macro, mercados, empresas e bancos centrais (destaques).
Nível 2: geopolítica e política.
Nível 3: outras notícias (crime, clima, curiosidades), que vão para "Vale a pena ler".

Regra: o título é comparado com listas de palavras-chave em português e inglês. Se houver
termo do nível 1, o item é nível 1; senão, se houver termo do nível 2, é nível 2; senão, se
houver termo do nível 3, é nível 3. Se o título não tiver nenhum termo, a mesma regra vale
para o resumo. Sem nenhum termo, vale o nível padrão da pasta do feed. Feeds oficiais de economia (bancos centrais, câmbio, bolsa,
acadêmicos) são sempre nível 1.

Uso como programa: python3 priority.py entrada.json [saida.json]
A entrada é uma lista de itens (ou um objeto com a chave "items"), cada um com
"title", "summary" e, se houver, "feed" e "category". A saída recebe os campos
"tier" e "tier_reason" em cada item, ordenados por nível e depois por data.
"""
import json
import re
import sys
import unicodedata

# Pastas cujos itens são sempre nível 1, e feeds específicos com o mesmo tratamento.
FIXED_TIER1_CATEGORIES = {
    "BACEN · Copom", "BACEN · Geral", "FED · FOMC / Política Monetária", "FED · Geral",
    "FX", "EXCHANGE", "Acadêmicos",
}
FIXED_TIER1_FEEDS = {"ECB - European Central Bank", "Central bankers' speeches - english"}

# Nível padrão por pasta quando nenhuma palavra-chave aparece.
CATEGORY_DEFAULT = {
    "Notícias Global": 1, "Notícias Brasil": 1, "Substacks Brasil": 1, "Substacks Global": 1,
    "Sem pasta": 1, "Geop. Energy": 2, "OSINT": 3,
    "Busca: economia": 1, "Busca: política": 2, "Busca: outros": 3,
}
UNKNOWN_CATEGORY_DEFAULT = 2

# Termos sem acento e em minúsculas; "\w*" no fim aceita variações (plural, gênero etc.).
TIER1_TERMS = r"""
econom\w* macro\w* inflat\w* inflac\w* deflac\w* deflat\w* desinflac\w* disinflat\w*
gdp pib cpi ipca igp\w* pce ppi recess\w* recessao estagflac\w* stagflat\w*
payrolls? unemployment jobless desemprego caged labor\s+market mercado\s+de\s+trabalho wages? salario\w*
interest\s+rates? juros selic copom fomc fed federal\s+reserve powell warsh ecb bce lagarde boj
banco\s+central central\s+banks? bacen bcb galipolo rate\s+cuts? rate\s+hikes? corte\s+de\s+juros alta\s+de\s+juros
yields? bonds? treasur\w* t-bills? tesouro titulos?\s+publicos? curva\s+de\s+juros debentur\w*
liquidity liquidez repo balance\s+sheet balanco\s+patrimonial quantitative\s+tightening qt qe
credit\w* credito\w* debt divida\w* deficit\w* superavit\w* fiscal\w* arcabouco budget\w* orcament\w*
tax\w* impost\w* tribut\w* ibs cbs tariffs? tarifa\w* trade\s+war guerra\s+comercial exports? imports?
exportac\w* importac\w* balanca\s+comercial current\s+account
currenc\w* dollar dolar\w* euro yen yuan renminbi forex fx cambio\w* cambial
stocks? equit\w* shares acoes mercados? markets? wall\s+street s&p s\s*p\s+500 nasdaq dow\s+jones
ibovespa ibov b3 bolsa\w* ipos? etfs? fii\w* hedge\s+funds? fundos? funds? private\s+equity
earnings lucro\w* receita\w* faturamento revenue\w* profit\w* guidance dividend\w* buybacks? recompra
balanco\s+trimestral resultado\s+trimestral quarterly\s+results trimestre quarter
merger\w* acquisition\w* aquisic\w* fusao fusoes m&a takeover recuperacao\s+judicial falencia bankruptcy
banks? banking bancos? lender\w* insurer\w* seguradora\w*
oil crude brent wti opep opec petroleo combustive\w* gasolina diesel natural\s+gas lng gnl
commodit\w* gold ouro copper cobre minerio iron\s+ore soja soy\w* agro\w* safra
housing mortgage\w* imobiliari\w* retail\s+sales varejo consumer\s+spending consumo industria\w*
manufacturing pmi productivity produtividade investment\w* investiment\w* investor\w* investidor\w*
valuation\w* capex semiconductor\w* chips? data\s+centers?
nvidia apple microsoft alphabet google amazon meta tesla broadcom oracle berkshire jpmorgan
goldman morgan\s+stanley citigroup citi wells\s+fargo bank\s+of\s+america petrobras itau bradesco
banco\s+do\s+brasil santander ambev embraer vale3 mineradora\s+vale
energ\w* electricity eletricidade eletric\w* power\s+grid power\s+lines? utilit\w* renewabl\w* renovave\w* solar
nuclear\s+power offshore\s+wind wind\s+power eolic\w* mining mineracao subsea\s+cables? telecom\w*
hormuz ormuz demand demanda supply\s+chain\w* bitcoin crypto\w* cripto\w* stablecoin\w*
"""
TIER2_TERMS = r"""
wars? guerra\w* military militar\w* army exercito troops? tropas? missil\w* missile\w* drones? soldiers? soldados?
airstrikes? bombardeio\w* attack\w* ataque\w* invas\w* ceasefire cessar-fogo cessar\s+fogo
sanctions? sanc\w* blockade bloqueio\w* nato otan pentagon pentagono navy marinha defense defesa
ukrain\w* ucrani\w* russi\w* putin zelensk\w* kremlin china chines\w* beijing pequim xi\s+jinping taiwan
iran\w* teera tehran israel\w* gaza hamas hezbollah houthis? palestin\w* syria siria
yemen iemen north\s+korea coreia\s+do\s+norte venezuel\w* maduro geopolit\w* diplomac\w* diplomat\w* embaixad\w*
summit cupula treaty tratado
elections? eleic\w* eleitora\w* electoral voters? votac\w* campaign\w* campanha\w* midterms?
congress\w* congresso senate senado\w* senador\w* camara deputad\w* parliament\w* parlament\w*
white\s+house casa\s+branca trump biden vance administration governo\w* government\w* ministr\w*
presiden\w* prime\s+minister primeiro-ministro planalto lula bolsonaro tarcisio stf supremo
supreme\s+court legislac\w* legislation projeto\s+de\s+lei pec partido\w* party\s+leaders? politic\w*
protest\w* golpe\s+de\s+estado coup impeachment
"""
TIER3_TERMS = r"""
crimes? criminal\w* police policia\w* arrest\w* pres[oa]s? prisao murder\w* homicid\w* assassin\w*
shooting tiroteio roub\w* furto\w* robbery theft stolen sequestro kidnap\w* indict\w* sentenced
cocaine cocaina drugs? drogas? trafic\w* trafficking cartel\w* faccao gangs? milicia\w*
ransomware malware hackers? hacked hacking breach\w* vazamento\s+de\s+dados cyberattack\w* scam\w*
weather clima\s+tempo previsao\s+do\s+tempo storms? tempestade\w* temporal hurricane\w* furac\w*
typhoon tufao floods? flooding enchente\w* alagamento\w* chuva\w* rain\w* snow\w* neve heatwave
onda\s+de\s+calor earthquakes? terremoto\w* sismo wildfires? incendio\w* queimada\w* tornado\w*
celebrit\w* celebridade\w* famos[oa]s? sports? esporte\w* football futebol soccer olympic\w* olimpi\w*
movies? films? filme\w* music\w* musica\w* novela\w* recipe\w* receita\s+de travel\w* viagem viagens
curios\w* viral animals? animais rip obituar\w* in\s+memoriam faleceu
livros? books? telejornalismo cinema teatro museu\w* museum\w* artist\w*
"""


def _normalize(text):
    text = (text or "").lower().replace("irã", "iran")  # "irã" sem acento viraria "ira" (raiva, irá)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text)


def _compile(terms):
    parts = terms.split()
    # Termos com "\s+" foram escritos juntos acima; a divisão por espaço os mantém inteiros.
    return re.compile(r"(?<![\w&])(?:" + "|".join(parts) + r")(?![\w&])")


# Valores em dinheiro (US$ 2 bi, R$ 10 milhões, $228 million) também indicam economia.
MONEY_TERMS = r"(?:r|us|u\.s\.)?\$\s?\d[\d.,]* \d[\d.,]*\s?(?:bi|mi|tri|bn|billions?|millions?|trillions?|bilh\w*|milh\w*|trilh\w*)"

_PATTERNS = [
    (1, _compile(TIER1_TERMS + " " + MONEY_TERMS)),
    (2, _compile(TIER2_TERMS)),
    (3, _compile(TIER3_TERMS)),
]


def _first_hit(text):
    for tier, pattern in _PATTERNS:
        match = pattern.search(text)
        if match:
            return tier, match.group(0)
    return None


def classify(item):
    """Devolve (nível, motivo) para um item com title, summary, feed e category."""
    feed = item.get("feed") or ""
    category = item.get("category") or ""
    if category in FIXED_TIER1_CATEGORIES or feed in FIXED_TIER1_FEEDS:
        return 1, f"fonte oficial de economia ({category or feed})"
    # O título manda; o resumo só é usado quando o título não tem nenhum termo das listas,
    # porque resumos trazem palavras incidentais (um "dólar" numa notícia policial, por exemplo).
    for field in ("title", "summary"):
        hit = _first_hit(_normalize(item.get(field)))
        if hit:
            label = "título" if field == "title" else "resumo"
            return hit[0], f"{label}: {hit[1]}"
    tier = CATEGORY_DEFAULT.get(category, UNKNOWN_CATEGORY_DEFAULT)
    return tier, f"padrão da pasta ({category or 'sem pasta'})"


def annotate(items):
    """Acrescenta tier e tier_reason e ordena por nível e, dentro dele, do mais novo ao mais velho."""
    for item in items:
        item["tier"], item["tier_reason"] = classify(item)
    items.sort(key=lambda i: i.get("published") or "", reverse=True)
    items.sort(key=lambda i: i["tier"])  # ordenação estável: mantém a ordem por data dentro do nível
    return items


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
    counts = {t: sum(1 for i in items if i["tier"] == t) for t in (1, 2, 3)}
    print(f"nível 1: {counts[1]}, nível 2: {counts[2]}, nível 3: {counts[3]}")


if __name__ == "__main__":
    main()
