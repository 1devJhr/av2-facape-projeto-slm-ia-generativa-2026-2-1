"""Recuperação para o cenário RAG (protocolo §5, entrega E5).

Fluxo:
1. `fragmentar`: divide cada artigo de dados/processado/artigos.csv em trechos de
   `chunk_tokens` tokens (tokenizador do próprio bge-m3), com `sobreposicao` entre
   trechos vizinhos. Um trecho nunca cruza dois artigos, então todo trecho tem uma
   fonte única no formato da coluna `fonte` dos splits (ex.: L10973-art13).
2. `Indice.construir`: gera os embeddings dos trechos com o bge-m3 servido por um
   llama-server em modo `--embedding` e guarda em .cache/rag/ (fora do Git).
3. `Recuperador.recuperar`: embute a consulta, busca os top-k por cosseno sobre
   vetores normalizados e, se houver reranqueador, reordena os candidatos.
4. `formatar_contexto`: monta o bloco de contexto com prompts/contexto_rag_v1.txt.

A construção do índice é feita uma vez, antes das rodadas, e não entra na medição.
A recuperação de cada consulta entra na latência e na energia da rodada (protocolo §6).
"""
from __future__ import annotations

import csv
import hashlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import requests

from src.inferencia import PROMPTS, SIGLA_PARA_LEI

RAIZ = Path(__file__).resolve().parents[1]
ARTIGOS = RAIZ / "dados" / "processado" / "artigos.csv"
CACHE = RAIZ / ".cache" / "rag"


# ---------- Trechos ----------
@dataclass(frozen=True)
class Trecho:
    id: str        # <fonte>#<n>
    fonte: str     # id do artigo, mesmo formato da coluna `fonte` dos splits
    sigla: str
    artigo: str
    texto: str

    @property
    def referencia(self) -> str:
        return f"{SIGLA_PARA_LEI.get(self.sigla, self.sigla)}, art. {self.artigo}"


def ler_artigos(caminho: Path = ARTIGOS) -> list[dict]:
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fragmentar(artigos: list[dict], tokenizar: Callable[[str], list[int]],
               destokenizar: Callable[[list[int]], str], chunk_tokens: int,
               sobreposicao: float) -> list[Trecho]:
    """Divide cada artigo em janelas de `chunk_tokens` tokens que avançam de
    chunk_tokens * (1 - sobreposicao) tokens. Artigos curtos viram um trecho só,
    com o texto original."""
    if chunk_tokens <= 0 or not 0 <= sobreposicao < 1:
        raise ValueError("chunk_tokens > 0 e 0 <= sobreposicao < 1")
    passo = max(1, round(chunk_tokens * (1 - sobreposicao)))
    trechos: list[Trecho] = []
    for a in artigos:
        toks = tokenizar(a["texto"])
        if len(toks) <= chunk_tokens:
            pedacos = [a["texto"].strip()]
        else:
            pedacos = []
            for ini in range(0, len(toks), passo):
                pedacos.append(destokenizar(toks[ini:ini + chunk_tokens]).strip())
                if ini + chunk_tokens >= len(toks):
                    break
        for n, texto in enumerate(pedacos, 1):
            trechos.append(Trecho(f"{a['id']}#{n}", a["id"], a["sigla"], a["artigo"], texto))
    return trechos


# ---------- Clientes HTTP do llama-server ----------
def _normalizar(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    normas = np.linalg.norm(m, axis=-1, keepdims=True)
    return m / np.where(normas == 0, 1, normas)


class ClienteEmbeddings:
    """llama-server iniciado com --embedding (ver `args_embedder`)."""

    def __init__(self, url: str, lote: int = 16):
        self.url = url.rstrip("/")
        self.lote = lote
        # Uma conexão reaproveitada (keep-alive): abrir uma por chamada esgota as
        # portas locais do Windows (WinError 10048) ao fragmentar o corpus.
        self.http = requests.Session()

    def tokenizar(self, texto: str) -> list[int]:
        r = self.http.post(self.url + "/tokenize", json={"content": texto}, timeout=60)
        r.raise_for_status()
        return r.json()["tokens"]

    def destokenizar(self, tokens: list[int]) -> str:
        r = self.http.post(self.url + "/detokenize", json={"tokens": tokens}, timeout=60)
        r.raise_for_status()
        return r.json()["content"]

    def embeddings(self, textos: list[str]) -> np.ndarray:
        vetores = []
        for i in range(0, len(textos), self.lote):
            r = self.http.post(self.url + "/v1/embeddings",
                              json={"model": "local", "input": textos[i:i + self.lote]}, timeout=300)
            r.raise_for_status()
            dados = sorted(r.json()["data"], key=lambda d: d["index"])
            vetores.extend(d["embedding"] for d in dados)
        return _normalizar(np.array(vetores))


class ClienteReranker:
    """llama-server iniciado com --reranking (bge-reranker-v2-m3)."""

    def __init__(self, url: str):
        self.url = url.rstrip("/")
        self.http = requests.Session()

    def pontuar(self, consulta: str, documentos: list[str]) -> list[float]:
        r = self.http.post(self.url + "/v1/rerank",
                          json={"model": "local", "query": consulta, "documents": documentos},
                          timeout=120)
        r.raise_for_status()
        notas = [0.0] * len(documentos)
        for res in r.json()["results"]:
            notas[res["index"]] = float(res["relevance_score"])
        return notas


def args_embedder(cfg: dict) -> list[str]:
    """Argumentos extras do llama-server para servir embeddings ou reranking.
    O lote físico (-ub) precisa caber um trecho ou uma consulta inteira."""
    modo = ["--reranking"] if cfg.get("modo") == "reranking" else ["--embedding", "--pooling", "cls"]
    return modo + ["-b", str(cfg["contexto"]), "-ub", str(cfg["contexto"])]


def conferir_sha256(caminho: Path, esperado: str) -> None:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    if h.hexdigest() != esperado:
        raise RuntimeError(f"SHA-256 de {caminho.name} não confere com configs/modelos.yaml "
                           f"(obtido {h.hexdigest()}, esperado {esperado})")


# ---------- Índice ----------
class Indice:
    def __init__(self, trechos: list[Trecho], matriz: np.ndarray):
        if len(trechos) != len(matriz):
            raise ValueError("trechos e matriz com tamanhos diferentes")
        self.trechos = trechos
        self.matriz = _normalizar(matriz)

    @staticmethod
    def chave(chunk_tokens: int, sobreposicao: float, id_embedder: str) -> str:
        h = hashlib.sha256(ARTIGOS.read_bytes())
        h.update(f"|{chunk_tokens}|{sobreposicao}|{id_embedder}".encode())
        return h.hexdigest()[:16]

    @classmethod
    def construir(cls, cli: ClienteEmbeddings, chunk_tokens: int, sobreposicao: float,
                  id_embedder: str, usar_cache: bool = True) -> "Indice":
        """Fragmenta o corpus e gera os embeddings, reaproveitando o cache quando o
        corpus, os parâmetros de fragmentação e o embedder são os mesmos."""
        chave = cls.chave(chunk_tokens, sobreposicao, id_embedder)
        arq_vet, arq_meta = CACHE / f"indice-{chave}.npy", CACHE / f"indice-{chave}.json"
        if usar_cache and arq_vet.exists() and arq_meta.exists():
            trechos = [Trecho(**t) for t in json.loads(arq_meta.read_text(encoding="utf-8"))]
            return cls(trechos, np.load(arq_vet))
        trechos = fragmentar(ler_artigos(), cli.tokenizar, cli.destokenizar, chunk_tokens, sobreposicao)
        matriz = cli.embeddings([t.texto for t in trechos])
        CACHE.mkdir(parents=True, exist_ok=True)
        np.save(arq_vet, matriz)
        arq_meta.write_text(json.dumps([asdict(t) for t in trechos], ensure_ascii=False), encoding="utf-8")
        return cls(trechos, matriz)

    def buscar(self, vetor: np.ndarray, k: int) -> list[tuple[Trecho, float]]:
        sims = self.matriz @ _normalizar(vetor).ravel()
        k = min(k, len(sims))
        top = np.argpartition(-sims, k - 1)[:k]
        top = top[np.argsort(-sims[top], kind="stable")]
        return [(self.trechos[i], float(sims[i])) for i in top]


# ---------- Recuperação ----------
@dataclass
class Recuperacao:
    trechos: list[Trecho]
    notas: list[float]
    latencia_ms: float

    @property
    def fontes(self) -> list[str]:
        return [t.fonte for t in self.trechos]


class Recuperador:
    def __init__(self, cli: ClienteEmbeddings, indice: Indice, top_k: int,
                 limite_consulta_tokens: int, reranker: ClienteReranker | None = None,
                 candidatos_rerank: int = 20):
        self.cli = cli
        self.indice = indice
        self.top_k = top_k
        self.limite = limite_consulta_tokens
        self.reranker = reranker
        self.candidatos = max(candidatos_rerank, top_k)

    def _consulta(self, texto: str) -> str:
        """Entradas longas (resumo e classificação recebem o artigo inteiro) são
        cortadas no limite de tokens para caber no lote do embedder."""
        toks = self.cli.tokenizar(texto)
        return texto if len(toks) <= self.limite else self.cli.destokenizar(toks[: self.limite])

    def recuperar(self, texto: str, top_k: int | None = None) -> Recuperacao:
        k = top_k or self.top_k
        t0 = time.perf_counter()
        consulta = self._consulta(texto)
        vetor = self.cli.embeddings([consulta])[0]
        if self.reranker is None:
            achados = self.indice.buscar(vetor, k)
        else:
            cand = self.indice.buscar(vetor, self.candidatos)
            notas = self.reranker.pontuar(consulta, [t.texto for t, _ in cand])
            ordem = sorted(range(len(cand)), key=lambda i: -notas[i])[:k]
            achados = [(cand[i][0], notas[i]) for i in ordem]
        ms = (time.perf_counter() - t0) * 1000
        return Recuperacao([t for t, _ in achados], [round(s, 4) for _, s in achados], ms)


# ---------- Prompt ----------
def carregar_modelo_contexto(versao: str) -> str:
    return (PROMPTS / f"{versao}.txt").read_text(encoding="utf-8").strip()


def formatar_contexto(trechos: list[Trecho], modelo: str) -> str:
    blocos = [f"[{i}] {t.referencia}\n{t.texto}" for i, t in enumerate(trechos, 1)]
    return modelo.replace("{trechos}", "\n\n".join(blocos))
