from dataclasses import dataclass
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from data import BiHInstance, load_bih_instance
from evaluate import ValidationReport, validate_solution


@dataclass
class SolverResult:
    status: str
    routes: list[list[int]]
    arrival_times: list[list[float]]
    dropped_nodes: list[int]
    objective_value: int
    validation: ValidationReport


def solve_hvrptw_sd(
    inst: BiHInstance,
    time_limit_sec: int = 60,
    allow_drop_penalty: int = 0,
) -> SolverResult:
    n_nodes = len(inst.names)
    n_vehicles = len(inst.vehicle_names)
    depot = 0

    manager = pywrapcp.RoutingIndexManager(n_nodes, n_vehicles, depot)
    routing = pywrapcp.RoutingModel(manager)

    # 1. Per-vehicle travel+service time callbacks (no FORBIDDEN_ARC_COST inside time)
    service = inst.service_times
    allowed_per_node = inst.allowed_vehicles
    time_callbacks: list[int] = []

    for v_idx in range(n_vehicles):
        factor = float(inst.vehicle_speed_factors[v_idx])

        def make_time_cb(f: float):
            def time_cb(from_index: int, to_index: int) -> int:
                u = manager.IndexToNode(from_index)
                v = manager.IndexToNode(to_index)
                travel = inst.duration_min[u][v] / f
                srv = service[u] if u != depot else 0
                return int(round(travel + srv))
            return time_cb

        cb_idx = routing.RegisterTransitCallback(make_time_cb(factor))
        time_callbacks.append(cb_idx)
        routing.SetArcCostEvaluatorOfVehicle(cb_idx, v_idx)
        routing.SetFixedCostOfVehicle(int(inst.vehicle_fixed_costs[v_idx]), v_idx)

    # 2. Capacity dimension
    def demand_cb(from_index: int) -> int:
        node = manager.IndexToNode(from_index)
        return int(inst.demands[node])

    demand_cb_idx = routing.RegisterUnaryTransitCallback(demand_cb)
    routing.AddDimensionWithVehicleCapacity(
        demand_cb_idx,
        0,
        [int(c) for c in inst.vehicle_capacities],
        True,
        "Capacity",
    )

  # 3. Per-vehicle Time dimension (matches heterogeneous speed factors)
    time_dim_name = "Time"
    horizon = int(inst.time_windows[depot][1])
    routing.AddDimensionWithVehicleTransitAndCapacity(
        time_callbacks,
        horizon,                  # slack_max (int)
        [horizon] * n_vehicles,   # vehicle_capacities (list[int] per vehicle)
        False,                    # don't force start cumulative to 0
        time_dim_name,
    )
    time_dim = routing.GetDimensionOrDie(time_dim_name)

    # 4. Customer time windows & site dependencies
    for node in range(1, n_nodes):
        idx = manager.NodeToIndex(node)
        earliest, latest = inst.time_windows[node]
        time_dim.CumulVar(idx).SetRange(int(earliest), int(latest))

        allowed_vehicles = [int(v) for v in allowed_per_node[node]]
        if not allowed_vehicles:
            allowed_vehicles = list(range(n_vehicles))
        routing.VehicleVar(idx).SetValues(allowed_vehicles)

        if allow_drop_penalty > 0:
            routing.AddDisjunction([idx], int(allow_drop_penalty))

    # 5. Search parameters
    search_params = pywrapcp.DefaultRoutingSearchParameters()
    search_params.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    )
    search_params.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_params.time_limit.FromSeconds(time_limit_sec)

    solution = routing.SolveWithParameters(search_params)

    status_map = {
        0: "ROUTING_NOT_SOLVED",
        1: "ROUTING_SUCCESS",
        2: "ROUTING_FAIL",
        3: "ROUTING_FAIL_TIMEOUT",
        4: "ROUTING_INVALID",
    }
    status_str = status_map.get(routing.status(), str(routing.status()))

    if solution is None:
        empty_report = validate_solution(inst, [[] for _ in range(n_vehicles)])
        return SolverResult(
            status=status_str,
            routes=[[] for _ in range(n_vehicles)],
            arrival_times=[[] for _ in range(n_vehicles)],
            dropped_nodes=list(range(1, n_nodes)),
            objective_value=-1,
            validation=empty_report,
        )

    routes: list[list[int]] = []
    arrival_times: list[list[float]] = []
    visited_customers: set[int] = set()

    for v_idx in range(n_vehicles):
        index = routing.Start(v_idx)
        route: list[int] = []
        times: list[float] = []
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            route.append(node)
            times.append(float(solution.Value(time_dim.CumulVar(index))))
            if node != depot:
                visited_customers.add(node)
            index = solution.Value(routing.NextVar(index))
        end_node = manager.IndexToNode(index)
        route.append(end_node)
        times.append(float(solution.Value(time_dim.CumulVar(index))))

        if len(route) > 2:
            routes.append(route)
            arrival_times.append(times)
        else:
            routes.append([])
            arrival_times.append([])

    dropped = sorted(set(range(1, n_nodes)) - visited_customers)
    report = validate_solution(inst, routes)

    return SolverResult(
        status=status_str,
        routes=routes,
        arrival_times=arrival_times,
        dropped_nodes=dropped,
        objective_value=int(solution.ObjectiveValue()),
        validation=report,
    )


if __name__ == "__main__":
    inst = load_bih_instance(seed=42)
    res = solve_hvrptw_sd(inst, time_limit_sec=60, allow_drop_penalty=100_000_000)
    print(f"Status: {res.status} | Objective: {res.objective_value}")
    print(f"Dropped nodes: {[inst.names[i] for i in res.dropped_nodes]}")
    print(
        f"Validator feasible: {res.validation.feasible} | "
        f"Distance: {res.validation.total_distance_km} km | "
        f"Duration: {res.validation.total_duration_min} min"
    )
    for v_idx, route in enumerate(res.routes):
        if route:
            stops = " -> ".join(inst.names[n] for n in route)
            print(f"  {inst.vehicle_names[v_idx]}: {stops}")
    for v in res.validation.violations:
        print("  VIOLATION:", v)