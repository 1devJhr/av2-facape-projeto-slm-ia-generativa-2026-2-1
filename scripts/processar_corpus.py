"""Limpa o HTML do Planalto e segmenta cada ato em artigos.

Uso: python scripts/processar_corpus.py
Entrada: dados/bruto/*.htm  ->  Saída: dados/processado/artigos.csv
As regras de limpeza estão documentadas em dados/processado/regras-limpeza.txt.
"""
from __future__ import annotations

import csv
import hashlib
import re
from pathlib import Path

from bs4 import BeautifulSoup

RAIZ = Path(__file__).resolve().parents[1]
BRUTO = RAIZ / "dados" / "bruto"
SAIDA = RAIZ / "dados" / "processado" / "artigos.csv"

RE_ARTIGO = re.compile(r"^Art\.\s*(\d+)(?:º|°|o)?(?:\s*-\s*([A-Z]))?\.?\s", re.M)
RE_TITULO = re.compile(r"^(CAP[IÍ]TULO|T[IÍ]TULO|Se[çc][ãa]o|Subse[çc][ãa]o|LIVRO)\b", re.I)
RE_NOTA =re.compile(r"\((?:Reda[çc][ãa]o|Inclu[íi]d[oa]|Revogad[oa]|Vide|Vig[êe]ncia|Regulamento|Produ[çc][ãa]o de efeito)[^)]*\)", re.I)


def ler_html(caminho: Path) -> str:
    bruto = caminho.read_bytes()
    for enc in ("utf-8", "cp1252"):
        try:
            return bruto.decode(enc)
        except UnicodeDecodeError:
            continue
    return bruto.decode("latin-1")


def limpar(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    # Regra 1: texto riscado = dispositivo revogado ou com redação antiga.
    for tag in soup.find_all(["strike", "s", "del"]):
        tag.decompose()
    for tag in soup.find_all(["script", "style"]):
        tag.decompose()
    linhas = []
    for p in soup.find_all(["p", "h1", "h2", "h3", "h4"]):
        t = " ".join(p.get_text(" ").split())
        # Regra 5: descarta títulos estruturais (CAPÍTULO, Seção...), linhas
        # inteiras em maiúsculas e restos de notas (ex.: ")").
        if not t or RE_TITULO.match(t) or (t.isupper() and len(t) > 3) or t in {")", "("}:
            continue
        linhas.append(t)
    texto = "\n".join(linhas)
    # Regra 2: remove notas editoriais entre parênteses (Redação dada..., Incluído...).
    texto = RE_NOTA.sub("", texto)
    # Regra 3: normaliza espaços.
    texto = re.sub(r"[ \t]+", " ", texto)
    texto = re.sub(r" +([,.;:])", r"\1", texto)
    return texto


def segmentar(sigla: str, texto: str) -> list[dict]:
    marcas = list(RE_ARTIGO.finditer(texto))
    artigos, vistos = [], set()
    for i, m in enumerate(marcas):
        fim = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
        corpo = texto[m.start():fim].strip()
        num = m.group(1) + (f"-{m.group(2)}" if m.group(2) else "")
        # Regra 4: Leis que alteram outras leis citam artigos alheios entre aspas;
        # mantém a primeira ocorrência de cada número e descarta trechos muito curtos.
        if num in vistos or len(corpo) < 40:
            continue
        vistos.add(num)
        artigos.append({
            "id": f"{sigla}-art{num}",
            "sigla": sigla,
            "artigo": num,
            "n_caracteres": len(corpo),
            "sha256": hashlib.sha256(corpo.encode("utf-8")).hexdigest()[:16],
            "texto": corpo,
        })
    return artigos


def main() -> None:
    todos = []
    for caminho in sorted(BRUTO.glob("*.htm")):
        artigos = segmentar(caminho.stem, limpar(ler_html(caminho)))
        print(f"{caminho.stem}: {len(artigos)} artigos")
        todos.extend(artigos)
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with SAIDA.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(todos[0]))
        w.writeheader()
        w.writerows(todos)
    print(f"total: {len(todos)} artigos -> {SAIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
