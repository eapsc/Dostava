import csv
import statistics
import time

from data import load_bih_instance
from solver import solve_hvrptw_sd


def run_stress_test(
    seeds: list[int] | None = None,
    time_limit_sec: int = 30,
    out_csv: str = "stress_test_results.csv",
) -> None:
    if seeds is None:
        seeds = [42, 101, 202, 303, 404, 505, 606, 707, 808, 909]

    results: list[dict] = []

    for seed in seeds:
        inst = load_bih_instance(seed=seed)
        t0 = time.perf_counter()
        res = solve_hvrptw_sd(
            inst,
            time_limit_sec=time_limit_sec,
            allow_drop_penalty=100_000_000,
        )
        elapsed_sec = round(time.perf_counter() - t0, 2)

        active_vehicles = sum(1 for r in res.routes if r)
        results.append(
            {
                "seed": seed,
                "status": res.status,
                "feasible": res.validation.feasible,
                "served": res.validation.served_customers,
                "total_customers": len(inst.names) - 1,
                "dropped": len(res.dropped_nodes),
                "violations": len(res.validation.violations),
                "active_vehicles": active_vehicles,
                "distance_km": res.validation.total_distance_km,
                "duration_min": res.validation.total_duration_min,
                "objective": res.objective_value,
                "runtime_sec": elapsed_sec,
            }
        )
        print(
            f"seed={seed:3d} | {res.status:20s} | feasible={str(res.validation.feasible):5s} | "
            f"served={res.validation.served_customers}/{len(inst.names) - 1} | "
            f"km={res.validation.total_distance_km:7.2f} | time={elapsed_sec:5.2f}s"
        )

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    feasible_runs = [r for r in results if r["feasible"]]
    feasible_rate = (len(feasible_runs) / len(results)) * 100.0
    mean_km = (
        statistics.mean(r["distance_km"] for r in feasible_runs)
        if feasible_runs
        else 0.0
    )
    mean_runtime = statistics.mean(r["runtime_sec"] for r in results)

    print("\nSummary:")
    print(f"  Feasibility rate: {len(feasible_runs)}/{len(results)} ({feasible_rate:.1f}%)")
    print(f"  Mean distance (feasible runs): {mean_km:.2f} km")
    print(f"  Mean runtime: {mean_runtime:.2f} s")
    print(f"  Saved {out_csv}")


if __name__ == "__main__":
    run_stress_test()