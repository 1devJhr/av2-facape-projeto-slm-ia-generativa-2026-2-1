"""Executa a matriz de rodadas e registra uma linha por rodada em experiments/runs.csv.

Uso (E4 = zero_shot e few_shot, 3 modelos x 4 tarefas x 2 cenários x 3 seeds = 72 rodadas):
    python -m src.executar_rodadas --cenarios zero_shot few_shot
Uso (E5 = rag, 3 x 4 x 1 x 3 = 36 rodadas; o cenário rag roda sozinho):
    python -m src.executar_rodadas --cenarios rag
Uso (E6 = lora, 36 rodadas; roda sozinho porque o servidor sobe com --lora):
    python -m src.executar_rodadas --cenarios lora

Cada rodada processa todos os itens de teste da tarefa. Saídas item a item vão para
logs/execucao/<run_id>.jsonl e a energia (CodeCarbon) para logs/energia/.
Rodadas com status ok já presentes no runs.csv são puladas (retomável).

Teste de fumaça (--limite-itens N): não grava no runs.csv e manda todos os logs
(energia, execução e servidor) para logs/fumaca/, que fica fora do Git. Assim os
logs oficiais só recebem rodadas completas, medidas na máquina de referência.

Cenário rag: um segundo llama-server (bge-m3, --embedding) fica no ar durante as rodadas.
O índice é montado uma vez antes delas (fora da medição); a recuperação de cada item
entra na latência e na energia da rodada. Parâmetros em configs/experimento-base.yaml.

Cenário lora: o llama-server de cada modelo sobe com --lora <adaptador GGUF> (bloco
`adaptadores` de configs/modelos.yaml, pasta LABIA_DIR_ADAPTERS no .env). O prompt é o
mesmo do zero-shot, igual ao usado no treino (dados/splits/treino_chat.jsonl).
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import os
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

import yaml
from codecarbon import OfflineEmissionsTracker
from dotenv import load_dotenv

from src import metricas, rag
from src.inferencia import ServidorLlama, cliente, gerar, montar_mensagens

RAIZ = Path(__file__).resolve().parents[1]
RUNS = RAIZ / "experiments" / "runs.csv"
COLUNAS = [
    "run_id", "timestamp", "protocolo_versao", "config_versao", "prompt_versao", "modelo", "tarefa",
    "cenario", "seed", "repeticao", "n_itens", "n_in_total", "n_out_total", "formato_ok_taxa",
    "schema_ok_taxa", "qualidade", "metrica_qualidade", "latencia_ms_media", "energia_kwh",
    "custo_usd_1k", "agua_l", "hardware", "status", "observacao",
]
HARDWARE = "RTX3060-12GB|Ryzen5-4600G|24GB-RAM|llama.cpp-b12991-cuda13.5"
MSG_RETRY = ("Sua resposta anterior não está no formato pedido. Responda novamente SOMENTE com "
             "o objeto JSON no formato especificado, sem nenhum texto fora dele.")
PROMPT_VERSAO = "v1"


def ler_csv(caminho: Path) -> list[dict]:
    with caminho.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rodadas_feitas() -> set[tuple]:
    if not RUNS.exists() or RUNS.stat().st_size == 0:
        return set()
    return {(r["modelo"], r["tarefa"], r["cenario"], r["seed"]) for r in ler_csv(RUNS) if r["status"] == "ok"}


def gravar_linha(linha: dict) -> None:
    novo = not RUNS.exists() or RUNS.stat().st_size == 0
    with RUNS.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS)
        if novo:
            w.writeheader()
        w.writerow(linha)


def processar_item(cli, tarefa: str, item: dict, exemplos: list[dict], seed: int, ger: dict,
                   recuperador: rag.Recuperador | None = None, modelo_ctx: str | None = None) -> dict:
    contexto, ms_rec, extra = None, 0.0, {}
    if recuperador is not None:
        rec = recuperador.recuperar(item["entrada"])
        contexto, ms_rec = rag.formatar_contexto(rec.trechos, modelo_ctx), rec.latencia_ms
        extra = {
            "recuperados": rec.fontes, "notas_recuperacao": rec.notas, "latencia_rec_ms": round(ms_rec, 1),
            "fonte_recuperada": None if item["fonte"] == "nenhuma" else item["fonte"] in rec.fontes,
        }
    msgs = montar_mensagens(tarefa, item["entrada"], exemplos, PROMPT_VERSAO, contexto)
    r = gerar(cli, msgs, seed, ger)
    n_in, n_out, ms, tentativas = r.n_in, r.n_out, ms_rec + r.latencia_ms, 1
    formato_ok, schema_ok, obj = metricas.validar_formato(tarefa, r.texto)
    texto = r.texto
    if tarefa != "resumo_tecnico" and not schema_ok and ger.get("retries_formato", 0) > 0:
        msgs += [{"role": "assistant", "content": r.texto}, {"role": "user", "content": MSG_RETRY}]
        r2 = gerar(cli, msgs, seed, ger)
        n_in, n_out, ms, tentativas = n_in + r2.n_in, n_out + r2.n_out, ms + r2.latencia_ms, 2
        f2, s2, o2 = metricas.validar_formato(tarefa, r2.texto)
        if s2 or (f2 and not formato_ok):
            formato_ok, schema_ok, obj, texto = f2, s2, o2, r2.texto
    ouro_json = json.loads(item["ouro_json"]) if item["ouro_json"] else {}
    q = metricas.qualidade_item(tarefa, obj, schema_ok, item["ouro"], ouro_json)
    return {
        "id": item["id"], "estrato": item["estrato"], "saida": texto, "formato_ok": formato_ok,
        "schema_ok": schema_ok, "tentativas": tentativas, "n_in": n_in, "n_out": n_out,
        "latencia_ms": round(ms, 1), "ouro": item["ouro"], **q, **extra,
    }


def executar_rodada(cli, modelo: str, tarefa: str, cenario: str, seed: int, rep: int,
                    itens: list[dict], exemplos: list[dict], cfg: dict, dir_logs: Path,
                    recuperador: rag.Recuperador | None = None, modelo_ctx: str | None = None,
                    adapter: str | None = None) -> dict:
    ts = datetime.now(timezone.utc)
    run_id = f"{ts:%Y%m%dT%H%M%S}-{modelo.split('-instruct')[0]}-{tarefa}-{cenario}-s{seed}"
    dir_energia = dir_logs / "energia"
    dir_energia.mkdir(parents=True, exist_ok=True)
    tracker = OfflineEmissionsTracker(
        country_iso_code=cfg["eficiencia"]["energia"]["pais"], project_name=run_id,
        output_dir=str(dir_energia), output_file="energia_rodadas.csv", log_level="error",
        tracking_mode="machine", measure_power_secs=1,
    )
    tracker.start()
    try:
        resultados = [processar_item(cli, tarefa, it, exemplos, seed, cfg["geracao"], recuperador, modelo_ctx)
                      for it in itens]
    finally:
        tracker.stop()
    energia = float(tracker.final_emissions_data.energy_consumed)

    log = dir_logs / "execucao" / f"{run_id}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as f:
        for r in resultados:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    if tarefa == "classificacao_tematica":
        q = metricas.macro_f1([r["ouro"] for r in resultados], [r["predito"] for r in resultados])
    else:
        q = mean(r["q"] for r in resultados)
    ef = cfg["eficiencia"]
    n = len(resultados)
    custo_brl_1k = energia / n * 1000 * ef["custo"]["tarifa_eletrica_brl_kwh"]["valor"]
    retries = sum(r["tentativas"] > 1 for r in resultados)
    prompt_versao, obs = f"{tarefa}_{PROMPT_VERSAO}", f"retries={retries}"
    if recuperador is not None:
        crag = cfg["cenarios"]["rag"]
        prompt_versao += f"+{crag['prompt_contexto']}"
        acertos = [r["fonte_recuperada"] for r in resultados if r["fonte_recuperada"] is not None]
        acerto = mean(acertos) if acertos else float("nan")
        obs += (f";k={crag['top_k']};chunk={crag['chunk_tokens']};rerank={'sim' if crag['reranking'] else 'nao'}"
                f";acerto_fonte={acerto:.3f}")
    if adapter:
        obs += f";adapter={adapter}"
    return {
        "run_id": run_id, "timestamp": ts.isoformat(timespec="seconds"),
        "protocolo_versao": cfg["projeto"]["protocolo_versao"], "config_versao": cfg["projeto"]["versao"],
        "prompt_versao": prompt_versao, "modelo": modelo, "tarefa": tarefa,
        "cenario": cenario, "seed": seed, "repeticao": rep, "n_itens": n,
        "n_in_total": sum(r["n_in"] for r in resultados), "n_out_total": sum(r["n_out"] for r in resultados),
        "formato_ok_taxa": round(mean(r["formato_ok"] for r in resultados), 4),
        "schema_ok_taxa": round(mean(r["schema_ok"] for r in resultados), 4),
        "qualidade": round(q, 4), "metrica_qualidade": metricas.METRICA_POR_TAREFA[tarefa],
        "latencia_ms_media": round(mean(r["latencia_ms"] for r in resultados), 1),
        "energia_kwh": f"{energia:.6f}",
        "custo_usd_1k": round(custo_brl_1k / ef["custo"]["cotacao_usd_brl"]["valor"], 6),
        "agua_l": f"{energia * ef['agua']['pue'] * ef['agua']['wue_fonte_l_kwh']['valor']:.6f}",
        "hardware": HARDWARE, "status": "ok", "observacao": obs,
    }


def subir_servidor_auxiliar(pilha: ExitStack, cfg_srv: dict, dir_logs: Path) -> str:
    """Sobe o llama-server do embedder ou do reranker e devolve a URL base."""
    caminho = Path(os.environ["LABIA_DIR_MODELOS"]) / cfg_srv["arquivo"]
    rag.conferir_sha256(caminho, cfg_srv["sha256"])
    log = dir_logs / "execucao" / f"servidor-{cfg_srv['id']}.log"
    pilha.enter_context(ServidorLlama(os.environ["LABIA_DIR_LLAMA"], str(caminho), cfg_srv, log,
                                      rag.args_embedder(cfg_srv)))
    return f"http://127.0.0.1:{cfg_srv['porta']}"


def preparar_rag(pilha: ExitStack, cfg: dict, cfg_mod: dict, dir_logs: Path) -> tuple[rag.Recuperador, str]:
    crag = cfg["cenarios"]["rag"]
    cli_emb = rag.ClienteEmbeddings(subir_servidor_auxiliar(pilha, cfg_mod["embedder"], dir_logs))
    indice = rag.Indice.construir(cli_emb, crag["chunk_tokens"], crag["sobreposicao"], cfg_mod["embedder"]["id"])
    reranker = None
    if crag["reranking"]:
        reranker = rag.ClienteReranker(subir_servidor_auxiliar(pilha, cfg_mod["reranker"], dir_logs))
    print(f"RAG: {len(indice.trechos)} trechos (chunk={crag['chunk_tokens']}, k={crag['top_k']}, "
          f"rerank={'sim' if reranker else 'nao'})", flush=True)
    recuperador = rag.Recuperador(cli_emb, indice, crag["top_k"], crag["limite_consulta_tokens"],
                                  reranker, crag["candidatos_rerank"])
    return recuperador, rag.carregar_modelo_contexto(crag["prompt_contexto"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cenarios", nargs="+", default=["zero_shot", "few_shot"])
    ap.add_argument("--modelos", nargs="*", help="ids de configs/modelos.yaml (padrão: todos)")
    ap.add_argument("--tarefas", nargs="*")
    ap.add_argument("--seeds", nargs="*", type=int)
    ap.add_argument("--limite-itens", type=int,
                    help="só para teste de fumaça: não grava runs.csv e manda os logs para logs/fumaca/")
    args = ap.parse_args()
    if "rag" in args.cenarios and len(args.cenarios) > 1:
        ap.error("rode o cenário rag sozinho (--cenarios rag): o servidor do embedder fica no ar "
                 "durante as rodadas e entraria na energia dos outros cenários")
    if "lora" in args.cenarios and len(args.cenarios) > 1:
        ap.error("rode o cenário lora sozinho (--cenarios lora): o servidor do modelo sobe com o adaptador")

    load_dotenv(RAIZ / ".env")
    logging.getLogger("codecarbon").setLevel(logging.ERROR)
    cfg = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
    cfg_mod = yaml.safe_load((RAIZ / "configs" / "modelos.yaml").read_text(encoding="utf-8"))
    teste = ler_csv(RAIZ / "dados" / "splits" / "teste.csv")
    val = {r["id"]: r for r in ler_csv(RAIZ / "dados" / "splits" / "validacao.csv")}
    seeds = args.seeds or cfg["reprodutibilidade"]["seeds"]
    tarefas = args.tarefas or [t["id"] for t in cfg["tarefas"]]
    modelos = [m for m in cfg_mod["modelos"] if not args.modelos or m["id"] in args.modelos]
    feitas = rodadas_feitas()
    dir_logs = RAIZ / "logs" / "fumaca" if args.limite_itens else RAIZ / "logs"
    if args.limite_itens:
        print(f"teste de fumaça: nada vai para o runs.csv; logs em {dir_logs.relative_to(RAIZ)}/")

    with ExitStack() as pilha:
        recuperador, modelo_ctx = None, None
        if "rag" in args.cenarios and any(
                args.limite_itens or (m["id"], t, "rag", str(sd)) not in feitas
                for m in modelos for t in tarefas for sd in seeds):
            recuperador, modelo_ctx = preparar_rag(pilha, cfg, cfg_mod, dir_logs)
        for m in modelos:
            pendentes = [(t, c, s) for t in tarefas for c in args.cenarios for s in seeds
                         if args.limite_itens or (m["id"], t, c, str(s)) not in feitas]
            if not pendentes:
                print(f"[{m['id']}] nada pendente")
                continue
            caminho = str(Path(os.environ["LABIA_DIR_MODELOS"]) / m["arquivo"])
            log_srv = dir_logs / "execucao" / f"servidor-{m['id']}.log"
            extras, adapter = [], None
            if "lora" in args.cenarios:
                ad = (cfg_mod.get("adaptadores") or {}).get(m["id"])
                if ad is None:
                    raise SystemExit(f"sem adaptador LoRA para {m['id']} no bloco `adaptadores` de configs/modelos.yaml")
                cam_ad = Path(os.environ["LABIA_DIR_ADAPTERS"]) / ad["arquivo"]
                rag.conferir_sha256(cam_ad, ad["sha256"])
                extras, adapter = ["--lora", str(cam_ad)], ad["arquivo"]
            with ServidorLlama(os.environ["LABIA_DIR_LLAMA"], caminho, cfg_mod["llama_cpp"], log_srv, extras):
                cli = cliente()
                for tarefa, cenario, seed in pendentes:
                    itens = [r for r in teste if r["tarefa"] == tarefa][: args.limite_itens]
                    ids_ex = cfg["cenarios"]["few_shot"]["exemplos"][tarefa] if cenario == "few_shot" else []
                    exemplos = [val[i] for i in ids_ex]
                    rep = seeds.index(seed) + 1 if seed in seeds else 0
                    rec = recuperador if cenario == "rag" else None
                    linha = executar_rodada(cli, m["id"], tarefa, cenario, seed, rep, itens, exemplos, cfg,
                                            dir_logs, rec, modelo_ctx, adapter)
                    print(f"[{m['id']}] {tarefa:24s} {cenario:9s} seed={seed} Q={linha['qualidade']:.3f} "
                          f"fmt={linha['formato_ok_taxa']:.2f} lat={linha['latencia_ms_media']:.0f}ms "
                          f"E={float(linha['energia_kwh']) * 1000:.2f}Wh", flush=True)
                    if not args.limite_itens:
                        gravar_linha(linha)


if __name__ == "__main__":
    main()
