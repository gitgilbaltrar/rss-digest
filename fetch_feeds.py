#!/usr/bin/env python3
"""Lê os feeds de feeds.json e grava em data/latest.json os itens novos desde a última execução.

"Novo" = link que ainda não apareceu em nenhuma execução anterior (registro em data/seen.json),
com data de publicação nas últimas 72 horas (24 horas na primeira execução).
Cada item recebe um nível de prioridade (tier 1, 2 ou 3) calculado por priority.py.
"""
import argparse
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests

import priority

ROOT = Path(__file__).resolve().parent
MAX_AGE_HOURS = 72           # limite de idade para um item contar como novo
FIRST_RUN_HOURS = 24         # na primeira execução, sem histórico, só as últimas 24h
MAX_UNDATED_PER_FEED = 5     # itens sem data: no máximo 5 novos por feed
SEEN_RETENTION_DAYS = 30     # quanto tempo lembrar de um link já visto
MAX_SUMMARY_CHARS = 400
TIMEOUT = 25
WORKERS = 16
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; rss-digest/1.0; personal feed reader)",
    "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.9, */*;q=0.5",
}


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def clean(text, limit=None):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def entry_time(entry):
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        t = entry.get(key)
        if t:
            return datetime(*t[:6], tzinfo=timezone.utc)
    return None


def entry_key(entry):
    return (entry.get("link") or entry.get("id") or entry.get("title") or "").strip()


def download(feed):
    """Baixa e interpreta um feed, com uma nova tentativa em caso de falha."""
    last_error = None
    for attempt in range(2):
        try:
            r = requests.get(feed["url"], headers=HEADERS, timeout=TIMEOUT)
            r.raise_for_status()
            parsed = feedparser.parse(r.content)
            if not parsed.entries and parsed.bozo:
                raise ValueError(f"feed inválido ({type(parsed.bozo_exception).__name__})")
            return parsed.entries
        except Exception as exc:  # noqa: BLE001 - qualquer falha vira status do feed
            last_error = exc
            if attempt == 0:
                time.sleep(3)
    if isinstance(last_error, requests.HTTPError) and last_error.response is not None:
        return f"HTTP {last_error.response.status_code}"
    return f"{type(last_error).__name__}: {clean(str(last_error), 150)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--feeds", default=ROOT / "feeds.json", type=Path)
    ap.add_argument("--data-dir", default=ROOT / "data", type=Path)
    args = ap.parse_args()

    feeds = json.loads(args.feeds.read_text(encoding="utf-8"))
    args.data_dir.mkdir(parents=True, exist_ok=True)
    seen_path = args.data_dir / "seen.json"
    latest_path = args.data_dir / "latest.json"

    now = datetime.now(timezone.utc)
    seen = json.loads(seen_path.read_text(encoding="utf-8")) if seen_path.exists() else {}
    first_run = not seen
    min_time = now - timedelta(hours=FIRST_RUN_HOURS if first_run else MAX_AGE_HOURS)

    previous_generated = None
    if latest_path.exists():
        try:
            previous_generated = json.loads(latest_path.read_text(encoding="utf-8")).get("generated_at")
        except (ValueError, OSError):
            pass

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(download, feeds))

    items, feed_status = [], []
    for feed, result in zip(feeds, results):
        if isinstance(result, str):
            feed_status.append({"name": feed["name"], "status": "falha", "error": result})
            continue
        new_count, undated_new, newest = 0, 0, None
        for entry in result:
            key = entry_key(entry)
            if not key:
                continue
            published = entry_time(entry)
            if published and (newest is None or published > newest):
                newest = published
            already_seen = key in seen
            seen[key] = iso(now)  # última vez visto; vale também para itens antigos, que nunca contam como novos
            if already_seen:
                continue
            if published is None:
                if undated_new >= MAX_UNDATED_PER_FEED:
                    continue
                undated_new += 1
            elif published < min_time or published > now + timedelta(hours=2):
                continue
            items.append({
                "published": iso(published) if published else None,
                "feed": feed["name"],
                "category": feed["category"],
                "title": clean(entry.get("title")),
                "link": entry.get("link") or "",
                "summary": clean(entry.get("summary") or entry.get("description"), MAX_SUMMARY_CHARS),
            })
            new_count += 1
        feed_status.append({
            "name": feed["name"],
            "status": "ok",
            "new_items": new_count,
            "newest_item": iso(newest) if newest else None,
        })

    cutoff = iso(now - timedelta(days=SEEN_RETENTION_DAYS))
    seen = {k: v for k, v in seen.items() if v >= cutoff}

    priority.annotate(items)  # nível 1, 2 ou 3 e ordenação por nível e data
    failed = [f for f in feed_status if f["status"] == "falha"]
    out = {
        "generated_at": iso(now),
        "previous_generated_at": previous_generated,
        "first_run": first_run,
        "feeds_total": len(feeds),
        "feeds_ok": len(feeds) - len(failed),
        "items_count": len(items),
        "tier_counts": {str(t): sum(1 for i in items if i["tier"] == t) for t in (1, 2, 3)},
        "failed_feeds": failed,
        "feeds": feed_status,
        "items": items,
    }
    latest_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    seen_path.write_text(json.dumps(seen, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    print(f"{out['feeds_ok']}/{out['feeds_total']} feeds lidos, {len(items)} itens novos, {len(failed)} falhas")


if __name__ == "__main__":
    main()
