# ============================================================
#  fetch_lattes.py — Coleta de dados do currículo Lattes
# ============================================================
#  STATUS: Implementação completa (parser funcional do XML Lattes)
#
#  Estratégia:
#    1) Exportar o XML pelo site do Lattes (botão "Exportar currículo")
#    2) Salvar em backend/data/lattes.xml
#    3) Este script parseia e gera JSON pronto para o frontend
#    4) Rodar via cron diário (ou GitHub Actions)
#
#  Como rodar manualmente:
#    cd backend
#    pip install lxml
#    python jobs/fetch_lattes.py
# ============================================================

import json
import re
from datetime import datetime
from pathlib import Path
from lxml import etree

# >>> CONFIGURAÇÃO <<< (ajustar aqui)
LATTES_XML_PATH = Path(__file__).parent.parent / "data" / "lattes.xml"
OUTPUT_PATH     = Path(__file__).parent.parent / "data" / "lattes_cache.json"
SEU_CNPQ_LATTES = "http://lattes.cnpq.br/0389309199791688"
# <<< FIM CONFIGURAÇÃO >>>


def _text(el) -> str:
    """Extrai texto de um elemento, juntando todos os descendentes."""
    if el is None:
        return ""
    return " ".join(t.strip() for t in el.itertext() if t.strip())


def _ano(el) -> int | None:
    raw = _text(el)
    m = re.search(r"\b(19|20)\d{2}\b", raw)
    return int(m.group()) if m else None


def parse_publicacoes(root) -> list[dict]:
    """Extrai artigos publicados (periódicos) e capítulos de livros."""
    items = []

    # Artigos em periódicos
    for art in root.iter("ARTIGO-PUBLICADO"):
        dados = art.find("DADOS-BASICOS-DO-ARTIGO")
        info  = art.find("DETALHAMENTO-DO-ARTIGO")
        if dados is None:
            continue
        items.append({
            "tipo":      "publicacao",
            "subtipo":   "Artigo",
            "titulo":    _text(dados.find("TITULO-DO-ARTIGO")),
            "ano":       _ano(dados.find("ANO-DO-ARTIGO")),
            "autores":   [_text(a) for a in art.iter("NOME-COMPLETO-DO-AUTOR") if _text(a)][:8],
            "veiculo":   _text(info.find("TITULO-DO-PERIODICO-OU-REVISTA")) if info is not None else "",
            "doi":       _text(dados.find("DOI")),
            "url":       SEU_CNPQ_LATTES,
        })

    # Capítulos de livros
    for cap in root.iter("CAPITULO-DE-LIVRO-PUBLICADO"):
        dados = cap.find("DADOS-BASICOS-DO-CAPITULO")
        info  = cap.find("DETALHAMENTO-DO-CAPITULO")
        if dados is None:
            continue
        items.append({
            "tipo":      "publicacao",
            "subtipo":   "Capítulo",
            "titulo":    _text(dados.find("TITULO-DO-CAPITULO-DO-LIVRO")),
            "ano":       _ano(dados.find("ANO")),
            "autores":   [_text(a) for a in cap.iter("NOME-COMPLETO-DO-AUTOR") if _text(a)][:8],
            "veiculo":   _text(info.find("TITULO-DO-LIVRO")) if info is not None else "",
            "doi":       _text(dados.find("DOI")),
            "url":       SEU_CNPQ_LATTES,
        })

    return items


def parse_eventos(root) -> list[dict]:
    """Extrai participações em congressos, simpósios, etc."""
    items = []
    for ev in root.iter("TRABALHO-EM-EVENTOS"):
        dados = ev.find("DADOS-BASICOS-DO-TRABALHO")
        info  = ev.find("DETALHAMENTO-DO-TRABALHO")
        if dados is None:
            continue
        items.append({
            "tipo":    "evento",
            "subtipo": _text(dados.find("NATUREZA")) or "Participação",
            "titulo":  _text(dados.find("TITULO-DO-TRABALHO")),
            "ano":     _ano(dados.find("ANO-DO-TRABALHO")),
            "local":   _text(info.find("CIDADE-DO-EVENTO")) if info is not None else "",
            "url":     SEU_CNPQ_LATTES,
        })
    return items


def parse_projetos(root) -> list[dict]:
    """Extrai projetos de pesquisa/extensão."""
    items = []
    for proj in root.iter("PROJETO-DE-PESQUISA"):
        items.append({
            "tipo":       "projeto",
            "subtipo":    "Projeto de pesquisa",
            "titulo":     _text(proj.find("NOME-DO-PROJETO")),
            "ano":        _ano(proj.find("ANO-INICIO")),
            "descricao":  _text(proj.find("DESCRICAO-DO-PROJETO"))[:400],
            "situacao":   _text(proj.find("SITUACAO")) or "Em andamento",
            "url":        SEU_CNPQ_LATTES,
        })
    return items


def parse_orientacoes(root) -> list[dict]:
    """Extrai orientações (em andamento + concluídas)."""
    items = []
    for ori in root.iter("ORIENTACOES-CONCLUIDAS"):
        dados = ori.find("DADOS-BASICOS-DE-ORIENTACOES-CONCLUIDAS")
        if dados is not None:
            items.append({
                "tipo":     "orientacao",
                "subtipo":  "Orientação concluída",
                "titulo":   _text(dados.find("TITULO")),
                "ano":      _ano(dados.find("ANO")),
                "orientando": _text(dados.find("NOME-DO-ORIENTADO")),
                "url":      SEU_CNPQ_LATTES,
            })
    for ori in root.iter("ORIENTACOES-EM-ANDAMENTO"):
        dados = ori.find("DADOS-BASICOS-DAS-ORIENTACOES-EM-ANDAMENTO")
        if dados is not None:
            items.append({
                "tipo":     "orientacao",
                "subtipo":  "Orientação em andamento",
                "titulo":   _text(dados.find("TITULO-DO-TRABALHO")),
                "ano":      _ano(dados.find("ANO")),
                "orientando": _text(dados.find("NOME-DO-ORIENTANDO")),
                "url":      SEU_CNPQ_LATTES,
            })
    return items


def main():
    if not LATTES_XML_PATH.exists():
        raise FileNotFoundError(
            f"XML do Lattes não encontrado em {LATTES_XML_PATH}.\n"
            f"Exporte pelo site do Lattes (botão 'Exportar currículo')."
        )

    tree = etree.parse(str(LATTES_XML_PATH))
    root = tree.getroot()

    all_items = (
        parse_publicacoes(root)
        + parse_eventos(root)
        + parse_projetos(root)
        + parse_orientacoes(root)
    )
    # Ordena por ano (mais recente primeiro); itens sem ano vão pro fim
    all_items.sort(key=lambda i: (i.get("ano") or 0), reverse=True)

    payload = {
        "ultima_coleta":  datetime.now().isoformat(timespec="seconds"),
        "fonte":          SEU_CNPQ_LATTES,
        "total":          len(all_items),
        "publicacoes":    [i for i in all_items if i["tipo"] == "publicacao"],
        "eventos":        [i for i in all_items if i["tipo"] == "evento"],
        "projetos":       [i for i in all_items if i["tipo"] == "projeto"],
        "orientacoes":    [i for i in all_items if i["tipo"] == "orientacao"],
        "timeline":       all_items,  # tudo misturado, ordenado por ano
    }

    OUTPUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ Lattes atualizado: {len(all_items)} itens em {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
