from dataclasses import dataclass
from data import BiHInstance


@dataclass
class ValidationReport:
    feasible: bool
    violations: list[str]
    total_distance_km: float
    total_duration_min: float
    served_customers: int


def validate_solution(
    inst: BiHInstance,
    routes: list[list[int]],  # each route: [0, c1, c2, ..., 0]
) -> ValidationReport:
    violations: list[str] = []
    total_distance_km = 0.0
    total_duration_min = 0.0
    visited: list[int] = []

    for v_idx, route in enumerate(routes):
        if len(route) <= 2:
            continue

        if route[0] != 0 or route[-1] != 0:
            violations.append(f"{inst.vehicle_names[v_idx]} must start and end at depot 0")

        load = 0
        t = float(inst.time_windows[0][0])

        for pos in range(len(route) - 1):
            u, w = route[pos], route[pos + 1]
            if w != 0 and v_idx not in inst.allowed_vehicles[w]:
                violations.append(
                    f"{inst.vehicle_names[v_idx]} not allowed at {inst.names[w]} (node {w})"
                )

            leg_km = inst.distance_km[u][w]
            leg_min = inst.duration_min[u][w] * inst.vehicle_speed_factors[v_idx]

            total_distance_km += leg_km
            total_duration_min += leg_min

            arrival = t + leg_min
            earliest, latest = inst.time_windows[w]
            start_service = max(arrival, float(earliest))

            if start_service > latest:
                violations.append(
                    f"{inst.vehicle_names[v_idx]} late at {inst.names[w]}: "
                    f"{start_service:.1f} > {latest}"
                )

            if w != 0:
                load += inst.demands[w]
                t = start_service + inst.service_times[w]
                visited.append(w)
            else:
                t = start_service

        cap = inst.vehicle_capacities[v_idx]
        if load > cap:
            violations.append(
                f"{inst.vehicle_names[v_idx]} overloaded: {load} > {cap}"
            )

    n_customers = len(inst.names) - 1
    expected = set(range(1, n_customers + 1))
    missing = sorted(expected - set(visited))
    duplicates = sorted({x for x in visited if visited.count(x) > 1})

    if missing:
        violations.append(f"Unserved nodes: {[inst.names[i] for i in missing]}")
    if duplicates:
        violations.append(f"Duplicate visits: {[inst.names[i] for i in duplicates]}")

    return ValidationReport(
        feasible=len(violations) == 0,
        violations=violations,
        total_distance_km=round(total_distance_km, 2),
        total_duration_min=round(total_duration_min, 1),
        served_customers=len(set(visited)),
    )


if __name__ == "__main__":
    from data import load_bih_instance

    inst = load_bih_instance()
    # Quick smoke test: truck 0 (index 0) visiting Travnik (restricted to vans) + overload
    bad_routes = [[0, 9, 1, 2, 3, 4, 5, 6, 7, 8, 0], [], [], []]
    report = validate_solution(inst, bad_routes)
    print("Smoke test feasible:", report.feasible)
    for v in report.violations:
        print(" -", v)