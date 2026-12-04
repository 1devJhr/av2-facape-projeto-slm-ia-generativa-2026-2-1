"""Métricas de formato e qualidade por tarefa (protocolo §4).

Todas as funções de qualidade devolvem valores em [0, 1].
"""
from __future__ import annotations

import json
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rouge_score import rouge_scorer
from sklearn.metrics import f1_score

CLASSES = (
    "financiamento_fomento", "incentivo_fiscal", "propriedade_intelectual",
    "recursos_humanos_pd", "infraestrutura_pesquisa", "cooperacao_ict_empresa",
)
Classe = Literal[
    "financiamento_fomento", "incentivo_fiscal", "propriedade_intelectual",
    "recursos_humanos_pd", "infraestrutura_pesquisa", "cooperacao_ict_empresa",
]

STOPWORDS = set(
    "a o e as os de da do das dos em no na nos nas um uma uns umas por para com que "
    "se ao aos à às é ou pela pelo pelas pelos seu sua seus suas".split()
)


# ---------- Esquemas (pydantic, chaves extras proibidas) ----------
class SaidaQA(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resposta: str = Field(min_length=1)
    fonte: str


class SaidaClassificacao(BaseModel):
    model_config = ConfigDict(extra="forbid")
    classe: Classe
    confianca: float = Field(ge=0, le=1)
    justificativa: str


class SaidaTextoFormal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parecer: str = Field(min_length=1)
    tema: Classe
    urgencia: Literal["alta", "media", "baixa"]
    palavras_chave: list[str] = Field(min_length=1)


ESQUEMAS = {
    "qa_factual": SaidaQA,
    "classificacao_tematica": SaidaClassificacao,
    "texto_formal": SaidaTextoFormal,
}


# ---------- Normalização ----------
def sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def normalizar(texto: str) -> str:
    t = sem_acento(texto.lower())
    t = re.sub(r"(\d)[.,](\d)", r"\1\2", t)        # 10.973 -> 10973, 0,5 -> 05
    t = re.sub(r"[^a-z0-9%/ ]", " ", t)
    return " ".join(t.split())


def tokens(texto: str) -> list[str]:
    return [t for t in normalizar(texto).split() if t not in STOPWORDS]


# ---------- Formato ----------
def extrair_json(texto: str) -> dict | None:
    """Tenta ler o objeto JSON da saída; aceita cercas ``` e texto em volta."""
    t = texto.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        obj = json.loads(t)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def validar_formato(tarefa: str, saida: str) -> tuple[bool, bool, dict | None]:
    """Retorna (formato_ok, schema_ok, objeto)."""
    if tarefa == "resumo_tecnico":
        texto = saida.strip()
        return bool(texto), bool(texto) and len(texto.split()) <= 120, {"resumo": texto}
    obj = extrair_json(saida)
    if obj is None:
        return False, False, None
    try:
        ESQUEMAS[tarefa].model_validate(obj)
        return True, True, obj
    except ValidationError:
        return True, False, obj


# ---------- Qualidade ----------
def f1_tokens(predito: str, ouro: str) -> float:
    p, o = tokens(predito), tokens(ouro)
    if not p or not o:
        return float(p == o)
    comum = sum(min(p.count(t), o.count(t)) for t in set(p))
    if comum == 0:
        return 0.0
    prec, rec = comum / len(p), comum / len(o)
    return 2 * prec * rec / (prec + rec)


_ROUGE = rouge_scorer.RougeScorer(["rougeL"], use_stemmer=False)


def rouge_l(predito: str, ouro: str) -> float:
    # rouge_score descarta caracteres não ASCII: remove acentos antes.
    return _ROUGE.score(sem_acento(ouro.lower()), sem_acento(predito.lower()))["rougeL"].fmeasure


def macro_f1(ouro: list[str], predito: list[str]) -> float:
    rotulos = sorted(set(ouro))
    return float(f1_score(ouro, predito, labels=rotulos, average="macro", zero_division=0))


def texto_formal_auto(obj: dict | None, schema_ok: bool, ouro: dict) -> dict:
    """Q automático da E4: média de 5 critérios (protocolo §4)."""
    if obj is None:
        return {"schema": 0.0, "tema": 0.0, "urgencia": 0.0, "palavras_chave": 0.0, "base_legal": 0.0, "q": 0.0}
    parecer = str(obj.get("parecer", ""))
    kws = obj.get("palavras_chave", [])
    kws = kws if isinstance(kws, list) else [str(kws)]
    alvo = normalizar(parecer + " " + " ".join(map(str, kws)))
    cobertura = [normalizar(k) in alvo for k in ouro["palavras_chave"]]
    base = normalizar(ouro["base_legal"])
    c = {
        "schema": float(schema_ok),
        "tema": float(obj.get("tema") == ouro["tema"]),
        "urgencia": float(obj.get("urgencia") == ouro["urgencia"]),
        "palavras_chave": sum(cobertura) / len(cobertura),
        "base_legal": float(base in normalizar(parecer)),
    }
    c["q"] = sum(c.values()) / 5
    return c


def qualidade_item(tarefa: str, obj: dict | None, schema_ok: bool, ouro: str, ouro_json: dict) -> dict:
    """Qualidade de um item. Para classificação, o Q da rodada é o Macro-F1 (calculado depois)."""
    if tarefa == "qa_factual":
        resp = str(obj.get("resposta", "")) if obj else ""
        return {"q": f1_tokens(resp, ouro) if resp else 0.0}
    if tarefa == "resumo_tecnico":
        resumo = obj["resumo"] if obj else ""
        return {"q": rouge_l(resumo, ouro) if resumo else 0.0}
    if tarefa == "classificacao_tematica":
        pred = obj.get("classe") if obj and obj.get("classe") in CLASSES else "invalido"
        return {"q": float(pred == ouro), "predito": pred}
    if tarefa == "texto_formal":
        return texto_formal_auto(obj, schema_ok, ouro_json)
    raise ValueError(tarefa)


METRICA_POR_TAREFA = {
    "qa_factual": "f1_tokens",
    "resumo_tecnico": "rouge_l_f",
    "classificacao_tematica": "macro_f1",
    "texto_formal": "texto_formal_auto",
}
