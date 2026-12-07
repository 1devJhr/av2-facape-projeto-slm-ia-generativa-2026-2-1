"""Reprodução em ambiente limpo: regenera todas as tabelas e figuras e confere com as versionadas.

Uso: python scripts/repro.py        (é o que `make repro` e o contêiner Docker executam)

Não precisa de GPU nem dos modelos: parte de experiments/runs.csv, logs/execucao/*.jsonl,
resultados/lora/*.json e das planilhas da avaliação humana, que estão no repositório.

1. Guarda o conteúdo atual de resultados/tabelas/*.csv|*.md e das saídas da avaliação humana.
2. Roda, em ordem: gerar_tabelas_e4, e5, e6 (a parte sem avaliação humana), analisar_avaliacao_humana,
   gerar_tabelas_e6 (de novo, agora com a correlação humano x automático) e gerar_tabelas_e7.
3. Compara (ignorando CRLF/LF) e falha se alguma tabela mudar. As figuras PNG são conferidas
   só como aviso, porque o render pode variar com a versão de fontes do sistema.
"""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASSOS = [
    "scripts/gerar_tabelas_e4.py",
    "scripts/gerar_tabelas_e5.py",
    "scripts/analisar_avaliacao_humana.py",
    "scripts/gerar_tabelas_e6.py",
    "scripts/gerar_tabelas_e7.py",
]


def assinatura(p: Path) -> str:
    dados = p.read_bytes()
    if p.suffix != ".png":
        dados = dados.replace(b"\r\n", b"\n")
    return hashlib.sha256(dados).hexdigest()


def arquivos() -> list[Path]:
    alvos = list((RAIZ / "resultados" / "tabelas").glob("*.csv"))
    alvos += list((RAIZ / "resultados" / "tabelas").glob("*.md"))
    alvos += [RAIZ / "resultados" / "avaliacao-humana" / n for n in ("notas_long.csv",)]
    alvos += list((RAIZ / "resultados" / "figuras").glob("*.png"))
    return sorted(p for p in alvos if p.exists())


def main() -> None:
    antes = {p: assinatura(p) for p in arquivos()}
    if not antes:
        sys.exit("ERRO: nenhuma tabela versionada encontrada em resultados/")
    for passo in PASSOS:
        print(f"==> python {passo}", flush=True)
        r = subprocess.run([sys.executable, str(RAIZ / passo)], cwd=RAIZ)
        if r.returncode != 0:
            sys.exit(f"ERRO: {passo} terminou com código {r.returncode}")
    depois = {p: assinatura(p) for p in arquivos()}

    mudaram = [p for p in antes if p in depois and antes[p] != depois[p]]
    novos = [p for p in depois if p not in antes]
    tabelas = [p for p in mudaram if p.suffix != ".png"]
    figuras = [p for p in mudaram if p.suffix == ".png"]
    rel = lambda p: p.relative_to(RAIZ).as_posix()  # noqa: E731
    print()
    print(f"conferidos: {len(antes)} arquivos ({sum(p.suffix != '.png' for p in antes)} tabelas, "
          f"{sum(p.suffix == '.png' for p in antes)} figuras)")
    for p in figuras:
        print(f"aviso: figura difere byte a byte (fontes/versão do renderizador): {rel(p)}")
    for p in novos:
        print(f"aviso: arquivo novo, ainda não versionado: {rel(p)}")
    if tabelas:
        print("ERRO: tabelas diferentes das versionadas:")
        for p in tabelas:
            print(f"  {rel(p)}")
        sys.exit(1)
    print("OK: todas as tabelas foram regeneradas a partir de experiments/runs.csv e conferem com as versionadas.")


if __name__ == "__main__":
    main()
