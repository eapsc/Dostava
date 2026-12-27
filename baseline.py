import csv
from data import BiHInstance, load_bih_instance
from evaluate import validate_solution
from solver import solve_hvrptw_sd


def nearest_neighbor_baseline(inst: BiHInstance) -> list[list[int]]:
    n = len(inst.names)
    n_vehicles = len(inst.vehicle_names)
    depot = 0
    unvisited = set(range(1, n))
    routes: list[list[int]] = [[] for _ in range(n_vehicles)]

    # Assign restricted nodes first, then remaining nodes by nearest allowed vehicle
    for v_idx in range(n_vehicles):
        load = 0
        t = float(inst.time_windows[0][0])
        curr = depot
        route = [depot]

        while True:
            candidates = [
                node
                for node in sorted(unvisited)
                if v_idx in inst.allowed_vehicles[node]
                and load + inst.demands[node] <= inst.vehicle_capacities[v_idx]
            ]
            if not candidates:
                break

            best_node = min(
                candidates,
                key=lambda node: inst.duration_min[curr][node]
                * inst.vehicle_speed_factors[v_idx],
            )
            travel = (
                inst.duration_min[curr][best_node]
                * inst.vehicle_speed_factors[v_idx]
            )
            arrival = t + travel
            earliest, latest = inst.time_windows[best_node]
            start = max(arrival, float(earliest))
            if start > latest:
                break

            route.append(best_node)
            load += inst.demands[best_node]
            t = start + inst.service_times[best_node]
            curr = best_node
            unvisited.remove(best_node)

        if len(route) > 1:
            route.append(depot)
            routes[v_idx] = route
        else:
            routes[v_idx] = []

    return routes


def run_ablations(seed: int = 42, out_csv: str = "ablation_results.csv") -> None:
    inst = load_bih_instance(seed=seed)

    # 1. Baseline
    nn_routes = nearest_neighbor_baseline(inst)
    nn_val = validate_solution(inst, nn_routes)

    # 2. Ablation: no site dependencies (temporarily allow all vehicles)
    orig_allowed = [list(x) for x in inst.allowed_vehicles]
    n_vehicles = len(inst.vehicle_names)
    inst.allowed_vehicles = [list(range(n_vehicles)) for _ in inst.names]
    no_sd_res = solve_hvrptw_sd(inst, time_limit_sec=10, allow_drop_penalty=100_000_000)
    inst.allowed_vehicles = orig_allowed
    no_sd_strict_val = validate_solution(inst, no_sd_res.routes)

    # 3. Full HVRPTW-SD
    full_res = solve_hvrptw_sd(inst, time_limit_sec=10, allow_drop_penalty=100_000_000)

    rows = [
        {
            "model": "NearestNeighbor+SiteFilter",
            "status": "HEURISTIC",
            "feasible": nn_val.feasible,
            "served": nn_val.served_customers,
            "distance_km": nn_val.total_distance_km,
            "duration_min": nn_val.total_duration_min,
            "violations": len(nn_val.violations),
        },
        {
            "model": "OR-Tools_NoSiteDep (checked vs SD)",
            "status": no_sd_res.status,
            "feasible": no_sd_strict_val.feasible,
            "served": no_sd_strict_val.served_customers,
            "distance_km": no_sd_strict_val.total_distance_km,
            "duration_min": no_sd_strict_val.total_duration_min,
            "violations": len(no_sd_strict_val.violations),
        },
        {
            "model": "Full_HVRPTW-SD",
            "status": full_res.status,
            "feasible": full_res.validation.feasible,
            "served": full_res.validation.served_customers,
            "distance_km": full_res.validation.total_distance_km,
            "duration_min": full_res.validation.total_duration_min,
            "violations": len(full_res.validation.violations),
        },
    ]

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    for r in rows:
        print(r)
    print(f"Saved {out_csv}")


if __name__ == "__main__":
    run_ablations()