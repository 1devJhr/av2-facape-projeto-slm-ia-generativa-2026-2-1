"""Inferência local via llama.cpp (llama-server, API compatível com OpenAI).

- ServidorLlama: sobe e derruba o llama-server para um modelo GGUF.
- montar_mensagens: monta o prompt (zero-shot ou few-shot) a partir de prompts/.
- gerar: uma chamada com seed fixa; devolve texto, tokens e latência.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import requests
from openai import OpenAI

RAIZ = Path(__file__).resolve().parents[1]
PROMPTS = RAIZ / "prompts"

SIGLA_PARA_LEI = {
    "L10973": "Lei 10.973/2004", "D9283": "Decreto 9.283/2018", "L13243": "Lei 13.243/2016",
    "L11196": "Lei 11.196/2005", "L9279": "Lei 9.279/1996",
}


# ---------- Servidor ----------
class ServidorLlama:
    def __init__(self, dir_llama: str, caminho_modelo: str, cfg_llama: dict, log: Path,
                 extras: list[str] | None = None):
        self.exe = Path(dir_llama) / "llama-server.exe"
        self.modelo = caminho_modelo
        self.cfg = cfg_llama
        self.log = log
        self.extras = extras or []   # ex.: --embedding (E5) ou --lora (E6)
        self.url = f"http://127.0.0.1:{cfg_llama['porta']}"
        self.proc: subprocess.Popen | None = None

    def __enter__(self) -> "ServidorLlama":
        args = [
            str(self.exe), "-m", self.modelo, "--port", str(self.cfg["porta"]),
            "-c", str(self.cfg["contexto"]), "-t", str(self.cfg["threads"]),
            "-ngl", str(self.cfg["n_gpu_layers"]), "--jinja", "-np", "1",
            *self.extras,
        ]
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.log.open("w", encoding="utf-8")
        self.proc = subprocess.Popen(args, stdout=self._fh, stderr=subprocess.STDOUT)
        for _ in range(240):
            if self.proc.poll() is not None:
                raise RuntimeError(f"llama-server encerrou; veja {self.log}")
            try:
                if requests.get(self.url + "/health", timeout=2).status_code == 200:
                    return self
            except requests.RequestException:
                pass
            time.sleep(0.5)
        raise TimeoutError("llama-server não ficou pronto em 120 s")

    def __exit__(self, *exc) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self._fh.close()


# ---------- Prompts ----------
def carregar_prompt(tarefa: str, versao: str = "v1") -> tuple[str, str]:
    texto = (PROMPTS / f"{tarefa}_{versao}.txt").read_text(encoding="utf-8")
    _, resto = texto.split("=== SYSTEM ===", 1)
    system, user = resto.split("=== USER ===", 1)
    return system.strip(), user.strip()


def resposta_exemplo(item: dict) -> str:
    """Resposta-modelo de um exemplo few-shot, no formato de saída da tarefa."""
    tarefa, ouro = item["tarefa"], item["ouro"]
    oj = json.loads(item["ouro_json"]) if item.get("ouro_json") else {}
    fonte = item["fonte"]
    if tarefa == "qa_factual":
        if fonte == "nenhuma":
            ref = "não consta"
        else:
            sigla, art = fonte.split("-art")
            ref = f"{SIGLA_PARA_LEI[sigla]}, art. {art}"
        return json.dumps({"resposta": ouro, "fonte": ref}, ensure_ascii=False)
    if tarefa == "resumo_tecnico":
        return ouro
    if tarefa == "classificacao_tematica":
        return json.dumps({
            "classe": ouro, "confianca": 0.9,
            "justificativa": f"O mecanismo jurídico principal do dispositivo é de {ouro.replace('_', ' ')}.",
        }, ensure_ascii=False)
    if tarefa == "texto_formal":
        return json.dumps({
            "parecer": ouro, "tema": oj["tema"], "urgencia": oj["urgencia"],
            "palavras_chave": oj["palavras_chave"],
        }, ensure_ascii=False)
    raise ValueError(tarefa)


def montar_mensagens(tarefa: str, entrada: str, exemplos: list[dict] | None = None,
                     versao: str = "v1", contexto: str | None = None) -> list[dict]:
    """`contexto` (cenário RAG) entra antes do pedido, na última mensagem do usuário;
    o system prompt é o mesmo dos outros cenários."""
    system, user_tpl = carregar_prompt(tarefa, versao)
    msgs = [{"role": "system", "content": system}]
    for ex in exemplos or []:
        msgs.append({"role": "user", "content": user_tpl.replace("{entrada}", ex["entrada"])})
        msgs.append({"role": "assistant", "content": resposta_exemplo(ex)})
    pedido = user_tpl.replace("{entrada}", entrada)
    msgs.append({"role": "user", "content": f"{contexto}\n\n{pedido}" if contexto else pedido})
    return msgs


# ---------- Geração ----------
@dataclass
class Resultado:
    texto: str
    n_in: int
    n_out: int
    latencia_ms: float


def cliente(url: str | None = None) -> OpenAI:
    return OpenAI(base_url=url or os.getenv("LLAMA_SERVER_URL", "http://127.0.0.1:8080/v1"),
                  api_key="llama-server")


def gerar(cli: OpenAI, mensagens: list[dict], seed: int, ger: dict) -> Resultado:
    t0 = time.perf_counter()
    r = cli.chat.completions.create(
        model="local", messages=mensagens, seed=seed,
        temperature=ger["temperatura"], top_p=ger["top_p"], max_tokens=ger["max_tokens_resposta"],
    )
    ms = (time.perf_counter() - t0) * 1000
    u = r.usage
    return Resultado(r.choices[0].message.content or "", u.prompt_tokens, u.completion_tokens, ms)
