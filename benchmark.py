#!/usr/bin/env python3
"""Benchmark script for pykatex throughput across modes and worker counts.

Usage:
    python benchmark.py [--equations N] [--workers W] [--iterations I]
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
import statistics
import time

from pykatex import check, check_batch
from tests.equations import get_all_valid_equations


def _run(name: str, fn: Callable[[], object], iterations: int) -> dict[str, float | str]:
    times = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return {
        "name": name,
        "min": min(times),
        "mean": statistics.mean(times),
        "median": statistics.median(times),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark pykatex throughput")
    parser.add_argument("--equations", type=int, default=2000)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--iterations", type=int, default=3)
    args = parser.parse_args()

    base = get_all_valid_equations()
    eqs = (base * (args.equations // len(base) + 1))[: args.equations]
    n = len(eqs)

    check("x^2")  # Warm up main thread

    cases: list[tuple[str, Callable[[], object]]] = [
        ("Single check() loop", lambda: [check(e, display_mode=True, strict="ignore") for e in eqs]),
        ("check_batch (1 worker, render)", lambda: check_batch(eqs, workers=1, display_mode=True, strict="ignore")),
        ("check_batch (1 worker, parse_only)", lambda: check_batch(eqs, parse_only=True, workers=1, display_mode=True, strict="ignore")),
        (f"check_batch ({args.workers} workers, render)", lambda: check_batch(eqs, workers=args.workers, display_mode=True, strict="ignore")),
        (f"check_batch ({args.workers} workers, parse_only)", lambda: check_batch(eqs, parse_only=True, workers=args.workers, display_mode=True, strict="ignore")),
    ]

    print(f"Equations: {n}, iterations: {args.iterations}\n")
    print(f"{'Mode':<42} {'Mean (s)':>10} {'Throughput (eq/s)':>20}")
    print("-" * 74)
    for name, fn in cases:
        stats = _run(name, fn, args.iterations)
        mean = float(stats["mean"])
        print(f"{name:<42} {mean:>10.4f} {n / mean:>20.1f}")


if __name__ == "__main__":
    main()
