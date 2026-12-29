"""Measure RAG compute, memory, latency and labelled cost estimates."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

import psutil

from .dataset import RESULTS
from .rag import get_rag_index, synthesize_cited_guidance
from .rag_eval import QUERY_PATH

OUTPUT_PATH = RESULTS / "rag_cost_benchmark.json"

# Labelled assumptions for local electricity estimates. These are not meter readings.
ASSUMED_CPU_WATTS = 15.0
ASSUMED_INR_PER_KWH = 8.0
ASSUMED_INR_PER_USD = 85.0


def _percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil(pct * len(ordered)) - 1))
    return ordered[idx]


def _energy_cost(cpu_seconds: float) -> dict:
    kwh = (ASSUMED_CPU_WATTS * cpu_seconds) / 3_600_000.0
    inr = kwh * ASSUMED_INR_PER_KWH
    return {
        "estimated_kwh": round(kwh, 8),
        "estimated_inr": round(inr, 6),
        "estimated_usd": round(inr / ASSUMED_INR_PER_USD, 8),
        "method": "estimated",
        "assumptions": {
            "cpu_watts": ASSUMED_CPU_WATTS,
            "inr_per_kwh": ASSUMED_INR_PER_KWH,
            "inr_per_usd": ASSUMED_INR_PER_USD,
            "note": "Energy is estimated from process CPU time and assumed laptop power draw. It is not a wall-meter measurement.",
        },
    }


def _gpu_status() -> dict:
    cuda = False
    device_name = None
    try:
        import torch

        cuda = bool(torch.cuda.is_available())
        if cuda:
            device_name = torch.cuda.get_device_name(0)
    except Exception:
        cuda = False
    return {
        "available": cuda,
        "device_name": device_name,
        "gpu_seconds": 0.0,
        "peak_gpu_memory_mib": None,
        "note": (
            "CUDA is available and was checked for this run."
            if cuda
            else "CUDA is not available to the local PyTorch build. Generation ran on CPU."
        ),
    }


def measure_costs(include_generation: bool = True) -> dict:
    queries = json.loads(QUERY_PATH.read_text(encoding="utf-8"))
    process = psutil.Process(os.getpid())

    index_cpu_start = process_time()
    index_wall_start = perf_counter()
    get_rag_index.cache_clear()
    get_rag_index()
    index_cpu = process_time() - index_cpu_start
    index_wall = perf_counter() - index_wall_start

    latencies = []
    cpu_start = process_time()
    wall_start = perf_counter()
    rss_peak = process.memory_info().rss
    cpu_samples = []
    for item in queries:
        started = perf_counter()
        synthesize_cited_guidance(f"{item['question']} {item['text']}", top_k=5, mode="hybrid")
        latencies.append((perf_counter() - started) * 1000.0)
        rss_peak = max(rss_peak, process.memory_info().rss)
        cpu_samples.append(process.cpu_percent(interval=None))
    extractive_cpu = process_time() - cpu_start
    extractive_wall = perf_counter() - wall_start
    extractive_rss_peak = rss_peak

    generation = {
        "attempted": False,
        "available": False,
        "note": "Generation cost was not measured in this run.",
    }
    if include_generation:
        generation["attempted"] = True
        try:
            from .rag_generate import generate_answer, load_generator

            load_start = process_time()
            load_wall = perf_counter()
            load_generator()
            load_cpu = process_time() - load_start
            load_elapsed = perf_counter() - load_wall
            gen_latencies = []
            gen_rss_peak = process.memory_info().rss
            gen_cpu_start = process_time()
            gen_wall_start = perf_counter()
            for item in queries:
                started = perf_counter()
                generate_answer(item["question"], item["text"])
                gen_latencies.append((perf_counter() - started) * 1000.0)
                gen_rss_peak = max(gen_rss_peak, process.memory_info().rss)
                rss_peak = max(rss_peak, gen_rss_peak)
            gen_cpu = process_time() - gen_cpu_start
            generation = {
                "attempted": True,
                "available": True,
                "model": "google/flan-t5-small",
                "model_load_cpu_seconds": round(load_cpu, 4),
                "model_load_wall_seconds": round(load_elapsed, 4),
                "query_count": len(queries),
                "cpu_seconds": round(gen_cpu, 4),
                "wall_seconds": round(perf_counter() - gen_wall_start, 4),
                "peak_rss_mib": round(gen_rss_peak / 2**20, 1),
                "p50_latency_ms": round(median(sorted(gen_latencies)), 2),
                "p95_latency_ms": round(_percentile(gen_latencies, 0.95), 2),
                "energy": _energy_cost(gen_cpu),
            }
        except Exception as exc:
            generation = {
                "attempted": True,
                "available": False,
                "error": str(exc),
                "note": "Local generation could not be loaded on this machine.",
            }

    report = {
        "benchmark": "rag_cost_v1",
        "paid_api_cost_usd": 0.0,
        "billed_infrastructure_usd": 0.0,
        "billed_infrastructure_note": (
            "Hirjo is running locally. There is no hosting, database or network invoice. "
            "This is not a claim that compute is free."
        ),
        "gpu": _gpu_status(),
        "indexing": {
            "cpu_seconds": round(index_cpu, 4),
            "wall_seconds": round(index_wall, 4),
            "energy": _energy_cost(index_cpu if index_cpu > 0 else index_wall),
            "cpu_timer_note": (
                "Windows process CPU time can report 0.0 for work shorter than the timer resolution. "
                "Wall time is recorded separately. If CPU time is 0, energy uses wall time as a labelled fallback."
            ),
        },
        "extractive_rag": {
            "query_count": len(queries),
            "cpu_seconds": round(extractive_cpu, 4),
            "wall_seconds": round(extractive_wall, 4),
            "mean_cpu_percent_sample": round(sum(cpu_samples) / len(cpu_samples), 2) if cpu_samples else 0.0,
            "peak_rss_mib": round(extractive_rss_peak / 2**20, 1),
            "p50_latency_ms": round(median(sorted(latencies)), 2),
            "p95_latency_ms": round(_percentile(latencies, 0.95), 2),
            "energy": _energy_cost(extractive_cpu),
        },
        "generative_rag": generation,
        "estimated_local_compute": {
            "indexing_plus_extractive_usd": _energy_cost(index_cpu + extractive_cpu)["estimated_usd"],
            "indexing_plus_extractive_inr": _energy_cost(index_cpu + extractive_cpu)["estimated_inr"],
            "generation_inr": generation.get("energy", {}).get("estimated_inr"),
            "generation_usd": generation.get("energy", {}).get("estimated_usd"),
            "note": (
                "These figures are labelled electricity estimates, not invoices. "
                "paid_api_cost_usd is 0 because no paid API was called."
            ),
        },
        "reporting_rule": (
            "Report paid_api_cost separately from estimated compute and infrastructure cost. "
            "Do not describe the system as zero total cost."
        ),
    }
    if not include_generation and OUTPUT_PATH.exists():
        previous = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        if previous.get("generative_rag", {}).get("available"):
            report["generative_rag"] = previous["generative_rag"]
            previous_compute = previous.get("estimated_local_compute") or {}
            report["estimated_local_compute"]["generation_inr"] = (
                previous_compute.get("generation_inr")
                or previous["generative_rag"].get("energy", {}).get("estimated_inr")
            )
            report["estimated_local_compute"]["generation_usd"] = (
                previous_compute.get("generation_usd")
                or previous["generative_rag"].get("energy", {}).get("estimated_usd")
            )
    RESULTS.mkdir(exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(measure_costs(), indent=2))
