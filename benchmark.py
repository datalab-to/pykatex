#!/usr/bin/env python3
"""
Benchmark script for pykatex performance testing.

Usage:
    python benchmark.py [--equations N] [--workers W] [--iterations I]

Example:
    python benchmark.py --equations 1000 --workers 8 --iterations 3
"""

import argparse
import statistics
import time
from typing import Callable

from pykatex import KaTeXValidator, KaTeXPool, validate_batch
from pykatex.test_equations import get_all_valid_equations


def benchmark(
    name: str,
    func: Callable,
    iterations: int = 3,
) -> dict:
    """Run a benchmark and return statistics."""
    times = []
    for _ in range(iterations):
        start = time.perf_counter()
        result = func()
        elapsed = time.perf_counter() - start
        times.append(elapsed)

    return {
        "name": name,
        "iterations": iterations,
        "min_time": min(times),
        "max_time": max(times),
        "mean_time": statistics.mean(times),
        "median_time": statistics.median(times),
        "std_dev": statistics.stdev(times) if len(times) > 1 else 0,
        "result": result,
    }


def print_results(results: dict, equation_count: int):
    """Print benchmark results."""
    print(f"\n{'='*60}")
    print(f"Benchmark: {results['name']}")
    print(f"{'='*60}")
    print(f"Equations processed: {equation_count}")
    print(f"Iterations: {results['iterations']}")
    print(f"Min time: {results['min_time']:.4f}s")
    print(f"Max time: {results['max_time']:.4f}s")
    print(f"Mean time: {results['mean_time']:.4f}s")
    print(f"Median time: {results['median_time']:.4f}s")
    print(f"Std dev: {results['std_dev']:.4f}s")
    print(f"Throughput: {equation_count / results['mean_time']:.1f} equations/second")


def main():
    parser = argparse.ArgumentParser(description="Benchmark pykatex performance")
    parser.add_argument(
        "--equations",
        type=int,
        default=500,
        help="Number of equations to validate (default: 500)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Number of worker threads for pool (default: 4)",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=3,
        help="Number of iterations for each benchmark (default: 3)",
    )
    args = parser.parse_args()

    # Generate test equations
    base_equations = get_all_valid_equations()
    multiplier = max(1, args.equations // len(base_equations) + 1)
    equations = (base_equations * multiplier)[: args.equations]
    print(f"\nUsing {len(equations)} equations for benchmarks")
    print(f"Worker threads: {args.workers}")
    print(f"Iterations per benchmark: {args.iterations}")

    # Warm up
    print("\nWarming up...")
    validator = KaTeXValidator()
    validator.validate("x^2")

    # Benchmark 1: Single-threaded sequential validation
    print("\nRunning single-threaded sequential benchmark...")
    results_single = benchmark(
        "Single-threaded Sequential",
        lambda: [validator.validate(eq) for eq in equations],
        iterations=args.iterations,
    )
    print_results(results_single, len(equations))

    # Benchmark 2: Single-threaded batch validation
    print("\nRunning single-threaded batch benchmark...")
    results_batch = benchmark(
        "Single-threaded Batch",
        lambda: validator.validate_batch(equations),
        iterations=args.iterations,
    )
    print_results(results_batch, len(equations))

    # Benchmark 2b: Single-threaded FAST batch validation
    print("\nRunning single-threaded FAST batch benchmark (parse only)...")
    results_fast = benchmark(
        "Single-threaded Fast Batch (parse only)",
        lambda: validator.validate_batch(equations, fast=True),
        iterations=args.iterations,
    )
    print_results(results_fast, len(equations))

    # Benchmark 3: Multi-threaded pool validation
    print("\nRunning multi-threaded pool benchmark...")

    def pool_benchmark():
        with KaTeXPool(num_workers=args.workers) as pool:
            return pool.validate_batch(equations)

    results_pool = benchmark(
        f"Multi-threaded Pool ({args.workers} workers)",
        pool_benchmark,
        iterations=args.iterations,
    )
    print_results(results_pool, len(equations))

    # Benchmark 4: Multi-threaded pool with different worker counts
    print("\nRunning scaling benchmark with different worker counts...")
    worker_counts = [1, 2, 4, 8]
    scaling_results = []

    for w in worker_counts:
        if w > args.workers * 2:
            break

        def pool_bench_w(workers=w):
            with KaTeXPool(num_workers=workers) as pool:
                return pool.validate_batch(equations)

        results = benchmark(
            f"Pool ({w} workers)",
            pool_bench_w,
            iterations=args.iterations,
        )
        throughput = len(equations) / results["mean_time"]
        scaling_results.append((w, throughput, results["mean_time"]))

    print(f"\n{'='*60}")
    print("Scaling Results")
    print(f"{'='*60}")
    print(f"{'Workers':<10} {'Throughput (eq/s)':<20} {'Time (s)':<15} {'Speedup':<10}")
    print("-" * 55)
    baseline = scaling_results[0][2] if scaling_results else 1
    for workers, throughput, time_taken in scaling_results:
        speedup = baseline / time_taken
        print(f"{workers:<10} {throughput:<20.1f} {time_taken:<15.4f} {speedup:<10.2f}x")

    # Summary
    print(f"\n{'='*60}")
    print("Summary")
    print(f"{'='*60}")
    single_throughput = len(equations) / results_single["mean_time"]
    batch_throughput = len(equations) / results_batch["mean_time"]
    fast_throughput = len(equations) / results_fast["mean_time"]
    pool_throughput = len(equations) / results_pool["mean_time"]

    print(f"Single-threaded sequential: {single_throughput:.1f} eq/s")
    print(f"Single-threaded batch: {batch_throughput:.1f} eq/s")
    print(f"Single-threaded FAST batch: {fast_throughput:.1f} eq/s  ** RECOMMENDED **")
    print(f"Multi-threaded pool ({args.workers} workers): {pool_throughput:.1f} eq/s")
    print(f"\nSpeedups over sequential:")
    print(f"  Batch: {batch_throughput/single_throughput:.2f}x")
    print(f"  Fast batch: {fast_throughput/single_throughput:.2f}x")
    print(f"  Pool: {pool_throughput/single_throughput:.2f}x")
    print(f"\nFast batch speedup over regular batch: {fast_throughput/batch_throughput:.2f}x")


if __name__ == "__main__":
    main()
