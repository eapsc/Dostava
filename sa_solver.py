from dataclasses import dataclass
import math
import random
import time

from data import BiHInstance, load_bih_instance
from evaluate import ValidationReport, validate_solution
from solver import SolverResult


@dataclass
class SAConfig:
    time_limit_sec: float = 30.0
    seed: int = 42
    t_start: float = 500.0
    t_end: float = 0.5
    penalty_unserved: float = 250_000.0
    penalty_duplicate: float = 250_000.0
    penalty_site: float = 100_000.0
    penalty_capacity: float = 50_000.0
    penalty_tw: float = 5_000.0
    penalty_depot: float = 10_000.0
    penalty_fleet: float = 100_000.0


def _route_cost_and_penalties(
    inst: BiHInstance,
    v_idx: int,
    customers: list[int],
    cfg: SAConfig,
) -> tuple[float, float, list[list[float]]]:
    if not customers:
        return 0.0, 0.0, []

    route = [0] + customers + [0]
    cost = float(inst.vehicle_fixed_costs[v_idx])
    penalty = 0.0
    load = 0
    t = float(inst.time_windows[0][0])
    times: list[float] = [t]

    for pos in range(len(route) - 1):
        u, w = route[pos], route[pos + 1]
        if w != 0 and v_idx not in inst.allowed_vehicles[w]:
            penalty += cfg.penalty_site

        leg_km = inst.distance_km[u][w]
        leg_min = inst.duration_min[u][w] * inst.vehicle_speed_factors[v_idx]
        cost += leg_km * float(inst.vehicle_cost_per_km[v_idx])

        arrival = t + leg_min
        earliest, latest = inst.time_windows[w]
        start_service = max(arrival, float(earliest))
        if start_service > latest:
            penalty += cfg.penalty_tw * (start_service - latest)

        if w != 0:
            load += inst.demands[w]
            t = start_service + inst.service_times[w]
        else:
            if start_service > inst.time_windows[0][1]:
                penalty += cfg.penalty_depot * (start_service - inst.time_windows[0][1])
            t = start_service
        times.append(t)

    cap = inst.vehicle_capacities[v_idx]
    if load > cap:
        penalty += cfg.penalty_capacity * (load - cap)

    return cost, penalty, [times]


def _score_state(
    inst: BiHInstance,
    routes_customers: list[list[int]],
    cfg: SAConfig,
) -> tuple[float, list[list[float]]]:
    n_customers = len(inst.names) - 1
    counts = [0] * (n_customers + 1)
    total_cost = 0.0
    total_penalty = 0.0
    arrival_times: list[list[float]] = []

    active_vehicles = 0
    for v_idx, custs in enumerate(routes_customers):
        if custs:
            active_vehicles += 1
        c, p, t_list = _route_cost_and_penalties(inst, v_idx, custs, cfg)
        total_cost += c
        total_penalty += p
        arrival_times.append(t_list[0] if t_list else [])

    if active_vehicles > len(inst.vehicle_names):
        total_penalty += cfg.penalty_fleet * (active_vehicles - len(inst.vehicle_names))

    for custs in routes_customers:
        for node in custs:
            counts[node] += 1

    dropped = [i for i in range(1, n_customers + 1) if counts[i] == 0]
    duplicates = sum(max(0, counts[i] - 1) for i in range(1, n_customers + 1))

    total_penalty += cfg.penalty_unserved * len(dropped)
    total_penalty += cfg.penalty_duplicate * duplicates

    return total_cost + total_penalty, arrival_times


def _initial_routes(inst: BiHInstance, rng: random.Random) -> list[list[int]]:
    n_vehicles = len(inst.vehicle_names)
    n_customers = len(inst.names) - 1
    routes: list[list[int]] = [[] for _ in range(n_vehicles)]
    loads = [0] * n_vehicles
    times = [float(inst.time_windows[0][0])] * n_vehicles
    currs = [0] * n_vehicles

    remaining = list(range(1, n_customers + 1))
    rng.shuffle(remaining)

    # First try feasible greedy insertion respecting site restrictions & capacity
    for node in remaining:
        best_choice: tuple[float, int] | None = None
        for v_idx in range(n_vehicles):
            if v_idx not in inst.allowed_vehicles[node]:
                continue
            if loads[v_idx] + inst.demands[node] > inst.vehicle_capacities[v_idx]:
                continue
            travel = inst.duration_min[currs[v_idx]][node] * inst.vehicle_speed_factors[v_idx]
            arrival = times[v_idx] + travel
            earliest, latest = inst.time_windows[node]
            start = max(arrival, float(earliest))
            if start > latest:
                continue
            delta = inst.distance_km[currs[v_idx]][node] * float(inst.vehicle_cost_per_km[v_idx])
            if best_choice is None or delta < best_choice[0]:
                best_choice = (delta, v_idx)

        if best_choice is not None:
            v_idx = best_choice[1]
            travel = inst.duration_min[currs[v_idx]][node] * inst.vehicle_speed_factors[v_idx]
            arrival = times[v_idx] + travel
            start = max(arrival, float(inst.time_windows[node][0]))
            routes[v_idx].append(node)
            loads[v_idx] += inst.demands[node]
            times[v_idx] = start + inst.service_times[node]
            currs[v_idx] = node

    assigned = {n for r in routes for n in r}
    leftovers = [n for n in range(1, n_customers + 1) if n not in assigned]
    for node in leftovers:
        candidates = [v for v in range(n_vehicles) if v in inst.allowed_vehicles[node]]
        v_idx = rng.choice(candidates) if candidates else rng.randrange(n_vehicles)
        routes[v_idx].append(node)

    return routes


def _neighbor(
    inst: BiHInstance,
    routes: list[list[int]],
    rng: random.Random,
) -> list[list[int]]:
    new_routes = [list(r) for r in routes]
    n_vehicles = len(new_routes)
    non_empty = [i for i, r in enumerate(new_routes) if r]
    if not non_empty:
        return new_routes

    move = rng.random()

    if move < 0.45:
        # Relocate one customer
        src = rng.choice(non_empty)
        src_pos = rng.randrange(len(new_routes[src]))
        node = new_routes[src].pop(src_pos)

        allowed_dests = [v for v in range(n_vehicles) if v in inst.allowed_vehicles[node]]
        dst = rng.choice(allowed_dests) if allowed_dests else rng.randrange(n_vehicles)
        dst_pos = rng.randint(0, len(new_routes[dst]))
        new_routes[dst].insert(dst_pos, node)
    elif move < 0.80:
        # Swap two customers (within or across routes)
        r1 = rng.choice(non_empty)
        p1 = rng.randrange(len(new_routes[r1]))
        r2 = rng.choice(non_empty)
        p2 = rng.randrange(len(new_routes[r2]))
        new_routes[r1][p1], new_routes[r2][p2] = new_routes[r2][p2], new_routes[r1][p1]
    else:
        # 2-opt segment reversal inside a route with >= 2 customers
        eligible = [i for i in non_empty if len(new_routes[i]) >= 2]
        if eligible:
            r_idx = rng.choice(eligible)
            route = new_routes[r_idx]
            i = rng.randrange(len(route) - 1)
            j = rng.randint(i + 1, len(route) - 1)
            route[i : j + 1] = reversed(route[i : j + 1])

    return new_routes


def solve_simulated_annealing(
    inst: BiHInstance,
    cfg: SAConfig | None = None,
) -> SolverResult:
    if cfg is None:
        cfg = SAConfig()

    rng = random.Random(cfg.seed)
    n_customers = len(inst.names) - 1
    n_vehicles = len(inst.vehicle_names)

    current = _initial_routes(inst, rng)
    current_score, current_times = _score_state(inst, current, cfg)

    best = [list(r) for r in current]
    best_score = current_score
    best_times = [list(t) for t in current_times]

    t_start_perf = time.perf_counter()
    step = 0

    while True:
        elapsed = time.perf_counter() - t_start_perf
        if elapsed >= cfg.time_limit_sec:
            break

        progress = min(1.0, elapsed / max(cfg.time_limit_sec, 1e-9))
        temp = cfg.t_start * ((cfg.t_end / cfg.t_start) ** progress)

        candidate = _neighbor(inst, current, rng)
        cand_score, cand_times = _score_state(inst, candidate, cfg)
        delta = cand_score - current_score

        if delta <= 0 or rng.random() < math.exp(-delta / max(temp, 1e-9)):
            current = candidate
            current_score = cand_score
            current_times = cand_times

            if current_score < best_score:
                best = [list(r) for r in current]
                best_score = current_score
                best_times = [list(t) for t in current_times]

        step += 1

    full_routes: list[list[int]] = [
        ([0] + r + [0]) if r else [] for r in best
    ]
    report: ValidationReport = validate_solution(inst, full_routes)
    visited = {n for r in best for n in r}
    dropped = sorted(set(range(1, n_customers + 1)) - visited)

    status = "SA_FEASIBLE" if report.feasible else "SA_INFEASIBLE"
    if len(full_routes) < n_vehicles:
        full_routes.extend([[]] * (n_vehicles - len(full_routes)))

    return SolverResult(
        status=status,
        routes=full_routes,
        arrival_times=best_times,
        dropped_nodes=dropped,
        objective_value=int(round(best_score)),
        validation=report,
    )


if __name__ == "__main__":
    for seed in (42, 101, 202):
        inst = load_bih_instance(seed=seed)
        t0 = time.perf_counter()
        res = solve_simulated_annealing(inst, SAConfig(time_limit_sec=10.0, seed=seed))
        dt = time.perf_counter() - t0
        print(
            f"seed={seed:3d} | {res.status:13s} | feasible={str(res.validation.feasible):5s} | "
            f"served={res.validation.served_customers}/{len(inst.names) - 1} | "
            f"km={res.validation.total_distance_km:7.2f} | cost={res.validation.total_cost:7.2f} | "
            f"time={dt:5.2f}s"
        )