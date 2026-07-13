# ============================================================
#  aggregate_feed.py — Funde PubMed + OpenEvidence em um único feed
# ============================================================
#  Este script roda APÓS fetch_pubmed.py e fetch_openevidence.py
#  e gera o feed_cache.json consumido pelo frontend.
# ============================================================

import json
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"


def main():
    pubmed_path  = DATA / "pubmed_cache.json"
    oe_path      = DATA / "openevidence_cache.json"
    output_path  = DATA / "feed_cache.json"

    feed = []

    if pubmed_path.exists():
        data = json.loads(pubmed_path.read_text(encoding="utf-8"))
        for it in data.get("itens", []):
            feed.append({
                **it,
                "data": it.get("data") or f"{it.get('ano', '')}-01-01",
            })

    if oe_path.exists():
        data = json.loads(oe_path.read_text(encoding="utf-8"))
        for it in data.get("itens", []):
            feed.append({
                "titulo": it.get("titulo", ""),
                "resumo": it.get("resumo", ""),
                "url":    it.get("url", ""),
                "fonte":  "OpenEvidence",
                "termo":  it.get("termo", ""),
                "data":   it.get("data", ""),
                "autores": [],
                "revista": "",
            })

    # Dedup por URL + ordena por data
    seen = set()
    deduped = []
    for it in feed:
        key = (it.get("url") or "") + (it.get("titulo") or "")
        if key in seen:
            continue
        seen.add(key)
        deduped.append(it)
    deduped.sort(key=lambda i: i.get("data", ""), reverse=True)

    payload = {
        "ultima_coleta": datetime.now().isoformat(timespec="seconds"),
        "total":         len(deduped),
        "itens":         deduped,
    }
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Feed agregado: {len(deduped)} itens em {output_path}")


if __name__ == "__main__":
    main()
