# ============================================================
#  fetch_pubmed.py — Coleta de publicações recentes via PubMed
# ============================================================
#  STATUS: Implementação completa
#
#  Usa a API oficial E-utilities do NCBI (PubMed).
#  - Sem chave: até 3 req/s
#  - Com chave (recomendado): até 10 req/s
#
#  Como rodar:
#    cd backend
#    pip install requests
#    python jobs/fetch_pubmed.py
# ============================================================

import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

# >>> CONFIGURAÇÃO <<<

# Termos MeSH de interesse (ajustar para a sua área)
MESH_TERMS = [
    "Evidence-Based Medicine",
    "Systematic Review",
    "Clinical Trials as Topic",
    "Cardiology",
    "Internal Medicine",
    "Primary Health Care",
]

# Janela de busca: publicações dos últimos N dias
LOOKBACK_DAYS = 7

# Chave da API (opcional, mas recomendado). Lê de variável de ambiente.
# Para definir:  setx NCBI_API_KEY "sua_chave"
NCBI_API_KEY = os.environ.get("NCBI_API_KEY", "")

OUTPUT_PATH = Path(__file__).parent.parent / "data" / "pubmed_cache.json"
# <<< FIM CONFIGURAÇÃO >>>

ESEARCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH  = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "site-luizricardo/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def search_pubmed_ids(query: str, days: int) -> list[str]:
    """Retorna lista de PMIDs recentes que casam com a query."""
    mindate = (datetime.now() - timedelta(days=days)).strftime("%Y/%m/%d")
    maxdate = datetime.now().strftime("%Y/%m/%d")
    params = {
        "db":      "pubmed",
        "term":    query,
        "mindate": mindate,
        "maxdate": maxdate,
        "datetype": "pdat",
        "retmax":  "20",
        "retmode": "json",
        "sort":    "pub_date",
    }
    if NCBI_API_KEY:
        params["api_key"] = NCBI_API_KEY

    url = f"{ESEARCH}?{urllib.parse.urlencode(params)}"
    data = json.loads(_get(url).decode("utf-8"))
    return data.get("esearchresult", {}).get("idlist", [])


def fetch_details(pmids: list[str]) -> list[dict]:
    """Busca metadados de uma lista de PMIDs."""
    if not pmids:
        return []
    params = {
        "db":      "pubmed",
        "id":      ",".join(pmids),
        "retmode": "xml",
    }
    if NCBI_API_KEY:
        params["api_key"] = NCBI_API_KEY

    url = f"{EFETCH}?{urllib.parse.urlencode(params)}"
    root = ET.fromstring(_get(url).decode("utf-8"))

    items = []
    for art in root.findall(".//PubmedArticle"):
        title = " ".join((art.findtext(".//ArticleTitle") or "").split())
        journal = art.findtext(".//Journal/Title") or ""
        year    = (art.findtext(".//JournalIssue/PubDate/Year")
                   or art.findtext(".//PubDate/Year")
                   or art.findtext(".//PubDate/MedlineDate") or "")[:4]
        authors = [
            f"{(a.findtext('ForeName') or '').strip()} {(a.findtext('LastName') or '').strip()}".strip()
            for a in art.findall(".//AuthorList/Author")
            if a.findtext("LastName")
        ][:5]
        pmid   = art.findtext(".//PMID") or ""
        abstract_parts = [
            (t.text or "").strip()
            for t in art.findall(".//Abstract/AbstractText")
        ]
        abstract = " ".join(p for p in abstract_parts if p)
        # Resumo curto: 1-2 frases
        short = (abstract[:280] + "…") if len(abstract) > 280 else abstract

        items.append({
            "pmid":     pmid,
            "titulo":   title,
            "autores":  authors,
            "revista":  journal,
            "ano":      year,
            "resumo":   short,
            "url":      f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "fonte":    "PubMed",
        })
    return items


def main():
    all_items = []
    for term in MESH_TERMS:
        try:
            ids = search_pubmed_ids(term, LOOKBACK_DAYS)
            print(f"  • {term}: {len(ids)} resultados")
            details = fetch_details(ids)
            for d in details:
                d["termo"] = term
            all_items.extend(details)
            time.sleep(0.4)  # respeita rate limit
        except Exception as e:
            print(f"  ⚠️  erro em '{term}': {e}")

    # Dedup por PMID
    seen = set()
    deduped = []
    for it in all_items:
        if it["pmid"] in seen:
            continue
        seen.add(it["pmid"])
        deduped.append(it)
    deduped.sort(key=lambda i: i.get("ano", ""), reverse=True)

    payload = {
        "ultima_coleta":  datetime.now().isoformat(timespec="seconds"),
        "lookback_days":  LOOKBACK_DAYS,
        "termos":         MESH_TERMS,
        "total":          len(deduped),
        "itens":          deduped,
    }
    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ PubMed: {len(deduped)} artigos salvos em {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
