from __future__ import annotations

import csv
from dataclasses import dataclass
import math
from pathlib import Path
import time
from typing import Callable

from data import BiHInstance
from evaluate import validate_solution
from solver import SolverResult, solve_hvrptw_sd


@dataclass
class BenchmarkSpec:
    name: str
    group: str                 
    filename: str              
    bks_distance: float        
    bks_source: str            
    fleet_mode: str = "single" 
    num_vehicles: int = 25
    vehicle_capacity: int = 200
    speed_factor: float = 1.0


DEFAULT_BENCHMARKS: list[BenchmarkSpec] = [
    BenchmarkSpec("C101", "C1 (clustered, narrow TW)", "C101.txt", 828.94, "Solomon BKS (SINTEF)"),
    BenchmarkSpec("C201", "C2 (clustered, wide TW)", "C201.txt", 591.56, "Solomon BKS (SINTEF)"),
    BenchmarkSpec("R101", "R1 (random, narrow TW)", "R101.txt", 1645.79, "Solomon BKS (SINTEF)"),
    BenchmarkSpec("R201", "R2 (random, wide TW)", "R201.txt", 1252.37, "Solomon BKS (SINTEF)"),
    BenchmarkSpec("RC101", "RC1 (mixed, narrow TW)", "RC101.txt", 1696.95, "Solomon BKS (SINTEF)"),
    BenchmarkSpec("RC201", "RC2 (mixed, wide TW)", "RC201.txt", 1406.94, "Solomon BKS (SINTEF)"),
]


def parse_solomon_file(path: Path) -> tuple[str, int, int, list[tuple[str, float, float, int, int, int, int]]]:
   
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    name = lines[0]

    veh_count = 25
    capacity = 200
    customer_start = 0

    for i, line in enumerate(lines):
        parts = line.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit() and i > 0 and lines[i - 1].upper().startswith("VEHICLE"):
            veh_count = int(parts[0])
            capacity = int(parts[1])
        if parts and parts[0] == "0" and len(parts) >= 7:
            customer_start = i
            break

    rows = []
    for line in lines[customer_start:]:
        parts = line.split()
        if len(parts) < 7:
            continue
        cust_id = parts[0]
        x = float(parts[1])
        y = float(parts[2])
        demand = int(float(parts[3]))
        ready = int(float(parts[4]))
        due = int(float(parts[5]))
        service = int(float(parts[6]))
        rows.append((cust_id, x, y, demand, ready, due, service))

    if not rows:
        raise ValueError(f"No nodes in Solomon file: {path}")

    return name, veh_count, capacity, rows


def build_benchmark_instance(spec: BenchmarkSpec, bench_dir: Path = Path("data")) -> BiHInstance:
    path = bench_dir / spec.filename
    if not path.exists():
        raise FileNotFoundError(
            f"Missing benchmark file: {path}"
        )

    inst_name, file_veh_count, file_cap, rows = parse_solomon_file(path)
    n = len(rows)

    names = ["DEPOT" if i == 0 else f"C{i}" for i in range(n)]
    coords = [(r[1], r[2]) for r in rows]  # (x, y) u ravni
    demands = [r[3] for r in rows]
    time_windows = [(r[4], r[5]) for r in rows]
    service_times = [r[6] for r in rows]

    
    dist = [[0.0] * n for _ in range(n)]
    dur = [[0.0] * n for _ in range(n)]
    for i in range(n):
        xi, yi = coords[i]
        for j in range(n):
            if i == j:
                continue
            xj, yj = coords[j]
            d = math.hypot(xi - xj, yi - yj)
            dist[i][j] = d
            dur[i][j] = d

    veh_n = max(file_veh_count, spec.num_vehicles)
    if spec.fleet_mode == "heterogeneous":
        
        half = veh_n // 2
        vehicle_names = [f"Small-{i+1}" for i in range(half)] + [f"Large-{i+1}" for i in range(veh_n - half)]
        vehicle_capacities = [max(1, int(file_cap * 0.7)) for _ in range(half)] + [
            int(file_cap * 1.25) for _ in range(veh_n - half)
        ]
        vehicle_fixed_costs = [0 for _ in range(veh_n)]
        vehicle_cost_per_km = [1.0 for _ in range(veh_n)]
        vehicle_speed_factors = [1.0 for _ in range(veh_n)]
    else:
        cap = spec.vehicle_capacity if spec.vehicle_capacity > 0 else file_cap
        vehicle_names = [f"V-{i+1}" for i in range(veh_n)]
        vehicle_capacities = [cap for _ in range(veh_n)]
        vehicle_fixed_costs = [0 for _ in range(veh_n)]
        vehicle_cost_per_km = [1.0 for _ in range(veh_n)]
        vehicle_speed_factors = [spec.speed_factor for _ in range(veh_n)]

    # Benchmark rules
    all_veh = list(range(veh_n))
    allowed_vehicles = [list(all_veh) for _ in range(n)]

    return BiHInstance(
        names=names,
        coords=coords,
        distance_km=dist,
        duration_min=dur,
        demands=demands,
        time_windows=time_windows,
        service_times=service_times,
        allowed_vehicles=allowed_vehicles,
        vehicle_names=vehicle_names,
        vehicle_capacities=vehicle_capacities,
        vehicle_fixed_costs=vehicle_fixed_costs,
        vehicle_speed_factors=vehicle_speed_factors,
        vehicle_cost_per_km=vehicle_cost_per_km,
    )


def run_benchmarks(
    solver_fn: Callable[[BiHInstance, int], SolverResult] = lambda inst, lim: solve_hvrptw_sd(
        inst, time_limit_sec=lim, allow_drop_penalty=100_000_000
    ),
    solver_name: str = "OR-Tools_GLS",
    specs: list[BenchmarkSpec] | None = None,
    bench_dir: Path = Path("data"),
    time_limit_sec: int = 15,
    out_csv: Path = Path("benchmark_results.csv"),
) -> list[dict]:
    specs = specs or DEFAULT_BENCHMARKS
    rows_out: list[dict] = []

    for spec in specs:
        inst = build_benchmark_instance(spec, bench_dir=bench_dir)
        t0 = time.perf_counter()
        res = solver_fn(inst, time_limit_sec)
        elapsed = round(time.perf_counter() - t0, 2)

        val = res.validation if res.validation is not None else validate_solution(inst, res.routes)
        obj_val = val.total_distance_km
        gap_pct = ((obj_val - spec.bks_distance) / spec.bks_distance) * 100.0 if spec.bks_distance > 0 else 0.0

        row = {
            "solver": solver_name,
            "instance": spec.name,
            "group": spec.group,
            "feasible": val.feasible,
            "served": f"{val.served_customers}/{len(inst.names) - 1}",
            "result_dist": round(obj_val, 2),
            "bks_dist": round(spec.bks_distance, 2),
            "gap_pct": round(gap_pct, 2),
            "bks_source": spec.bks_source,
            "runtime_sec": elapsed,
        }
        rows_out.append(row)
        print(
            f"{spec.name:5s} | feasible={str(val.feasible):5s} | "
            f"dist={obj_val:7.2f} | BKS={spec.bks_distance:7.2f} | "
            f"gap={gap_pct:+6.2f}% | t={elapsed:5.2f}s"
        )

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"Saved in {out_csv}")
    return rows_out


if __name__ == "__main__":
    run_benchmarks()