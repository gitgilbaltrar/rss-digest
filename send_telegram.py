"""Envia um resumo em Markdown para um chat do Telegram via Bot API.

Uso: python send_telegram.py outbox/resumo.md
Variáveis de ambiente: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID.

Só usa a biblioteca padrão. Converte o Markdown simples do resumo
(**negrito**, [texto](link), títulos #, listas "- ") para o HTML aceito
pelo Telegram, divide em mensagens de até ~4000 caracteres sem cortar
linhas e, se o Telegram recusar o HTML de um pedaço, reenvia esse pedaço
como texto puro.
"""

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

LIMITE = 4000  # o Telegram aceita 4096; folga para segurança

LINK = re.compile(r"\[([^\]]+)\]\((https?://[^\s)]+)\)")
NEGRITO = re.compile(r"\*\*(.+?)\*\*")
TITULO = re.compile(r"^#{1,6}\s+(.*)$")
ITEM = re.compile(r"^(\s*)[-*]\s+")


def linha_para_html(linha: str) -> str:
    """Converte uma linha de Markdown em HTML do Telegram (tags nunca cruzam linhas)."""
    m = TITULO.match(linha)
    if m:
        linha = f"**{m.group(1)}**"
    linha = ITEM.sub(lambda mm: mm.group(1) + "• ", linha)

    # Separa os links antes de escapar, para não estragar as URLs.
    partes = []
    pos = 0
    for mm in LINK.finditer(linha):
        partes.append(("texto", linha[pos:mm.start()]))
        partes.append(("link", mm.group(1), mm.group(2)))
        pos = mm.end()
    partes.append(("texto", linha[pos:]))

    saida = []
    for p in partes:
        if p[0] == "texto":
            saida.append(html.escape(p[1], quote=False))
        else:
            rotulo = html.escape(p[1], quote=False)
            url = html.escape(p[2], quote=True)
            saida.append(f'<a href="{url}">{rotulo}</a>')
    resultado = "".join(saida)
    # Negrito depois do escape: ** não é afetado pelo escape.
    resultado = NEGRITO.sub(r"<b>\1</b>", resultado)
    return resultado


def sem_formatacao(linha: str) -> str:
    m = TITULO.match(linha)
    if m:
        linha = m.group(1)
    linha = ITEM.sub(lambda mm: mm.group(1) + "• ", linha)
    linha = LINK.sub(r"\1 (\2)", linha)
    return linha.replace("**", "")


def dividir(linhas_md):
    """Agrupa as linhas em pedaços de até LIMITE caracteres (medidos no HTML).

    Devolve uma lista de pares (html, texto_puro) para cada pedaço.
    """
    pedacos = []
    atual_html, atual_txt, tam = [], [], 0

    def fechar():
        nonlocal atual_html, atual_txt, tam
        if any(l.strip() for l in atual_txt):
            pedacos.append(("\n".join(atual_html).strip(), "\n".join(atual_txt).strip()))
        atual_html, atual_txt, tam = [], [], 0

    for md in linhas_md:
        h = linha_para_html(md)
        if len(h) > LIMITE:
            # Linha gigante (raro): manda em texto puro, cortada.
            fechar()
            puro = sem_formatacao(md)
            for i in range(0, len(puro), LIMITE):
                trecho = puro[i:i + LIMITE]
                pedacos.append((html.escape(trecho, quote=False), trecho))
            continue
        # Prefere quebrar numa linha em branco quando o pedaço já está grande.
        if tam + len(h) + 1 > LIMITE or (not md.strip() and tam > LIMITE * 0.8):
            fechar()
        atual_html.append(h)
        atual_txt.append(sem_formatacao(md))
        tam += len(h) + 1
    fechar()
    return pedacos


def enviar(token, chat_id, texto, html_mode):
    dados = {
        "chat_id": chat_id,
        "text": texto,
        "link_preview_options": {"is_disabled": True},
    }
    if html_mode:
        dados["parse_mode"] = "HTML"
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(dados).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    for tentativa in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            corpo = {}
            try:
                corpo = json.load(e)
            except Exception:
                pass
            if e.code == 429 and tentativa < 3:
                espera = corpo.get("parameters", {}).get("retry_after", 5)
                time.sleep(int(espera) + 1)
                continue
            return {"ok": False, "error_code": e.code,
                    "description": corpo.get("description", str(e))}
        except urllib.error.URLError as e:
            if tentativa < 3:
                time.sleep(5)
                continue
            return {"ok": False, "description": str(e)}
    return {"ok": False, "description": "sem resposta"}


def main():
    if len(sys.argv) != 2:
        sys.exit("Uso: python send_telegram.py <arquivo.md>")
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        sys.exit("Faltam os secrets TELEGRAM_BOT_TOKEN e/ou TELEGRAM_CHAT_ID no repositório.")

    with open(sys.argv[1], encoding="utf-8") as f:
        linhas = f.read().replace("\r\n", "\n").split("\n")

    pedacos = dividir(linhas)
    if not pedacos:
        sys.exit("Arquivo vazio; nada a enviar.")

    falhas = 0
    for i, (h, puro) in enumerate(pedacos, 1):
        r = enviar(token, chat_id, h, html_mode=True)
        if not r.get("ok"):
            print(f"Parte {i}: HTML recusado ({r.get('description')}); reenviando como texto puro.")
            r = enviar(token, chat_id, puro, html_mode=False)
        if r.get("ok"):
            print(f"Parte {i}/{len(pedacos)} enviada.")
        else:
            falhas += 1
            print(f"Parte {i}/{len(pedacos)} FALHOU: {r.get('description')}")
        time.sleep(1)  # evita limite de envio
    if falhas:
        sys.exit(f"{falhas} parte(s) não foram enviadas.")


if __name__ == "__main__":
    main()
