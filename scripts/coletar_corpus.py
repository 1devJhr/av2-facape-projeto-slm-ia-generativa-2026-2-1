"""Baixa os atos oficiais do corpus para dados/bruto/ (pasta fora do Git).

Uso: python scripts/coletar_corpus.py
Registra URL, data de coleta e SHA-256 em dados/processado/manifesto_bruto.csv.
"""
from __future__ import annotations

import csv
import hashlib
from datetime import date
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parents[1]
BRUTO = RAIZ / "dados" / "bruto"
MANIFESTO = RAIZ / "dados" / "processado" / "manifesto_bruto.csv"

FONTES = {
    "L10973": ("Lei 10.973/2004 (Lei de Inovação)",
               "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.973.htm"),
    "D9283": ("Decreto 9.283/2018 (regulamenta o Marco Legal de CT&I)",
              "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/decreto/d9283.htm"),
    "L13243": ("Lei 13.243/2016 (Marco Legal de CT&I)",
               "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/lei/l13243.htm"),
    "L11196": ("Lei 11.196/2005 (Lei do Bem)",
               "https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2005/lei/l11196.htm"),
    "L9279": ("Lei 9.279/1996 (Propriedade Industrial)",
              "https://www.planalto.gov.br/ccivil_03/leis/l9279.htm"),
}

HEADERS = {
    # O servidor do Planalto recusa clientes sem User-Agent de navegador.
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) LabIA-coleta-academica",
    "Accept-Language": "pt-BR",
}


def main() -> None:
    BRUTO.mkdir(parents=True, exist_ok=True)
    MANIFESTO.parent.mkdir(parents=True, exist_ok=True)
    linhas = []
    for sigla, (titulo, url) in FONTES.items():
        destino = BRUTO / f"{sigla}.htm"
        if not destino.exists():
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            destino.write_bytes(r.content)
        conteudo = destino.read_bytes()
        linhas.append({
            "sigla": sigla,
            "titulo": titulo,
            "url": url,
            "licenca": "Domínio público (Lei 9.610/1998, art. 8º, IV)",
            "data_coleta": date.today().isoformat(),
            "bytes": len(conteudo),
            "sha256": hashlib.sha256(conteudo).hexdigest(),
        })
        print(f"{sigla}: {len(conteudo)} bytes")
    with MANIFESTO.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)


if __name__ == "__main__":
    main()
