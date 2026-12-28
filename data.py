from dataclasses import dataclass
import json
from pathlib import Path
import random


@dataclass
class BiHInstance:
    names: list[str]
    coords: list[tuple[float, float]]          # (lat, lon), index 0 = depot
    distance_km: list[list[float]]
    duration_min: list[list[float]]
    demands: list[int]
    time_windows: list[tuple[int, int]]        # (earliest, latest) in minutes
    service_times: list[int]
    allowed_vehicles: list[list[int]]          # vehicle IDs allowed per node
    vehicle_names: list[str]
    vehicle_capacities: list[int]
    vehicle_fixed_costs: list[int]
    vehicle_speed_factors: list[float]        # multiplier on duration_min (1.0 = fastest)
    vehicle_cost_per_km: list[float]          # cost per km per vehicle type (KM/km)


def load_bih_instance(
    matrix_path: str | Path = "bih_matrix.json",
    seed: int = 42,
) -> BiHInstance:
    payload = json.loads(Path(matrix_path).read_text(encoding="utf-8"))
    nodes = payload["nodes"]
    n = len(nodes)

    names = [node["name"] for node in nodes]
    coords = [(float(node["lat"]), float(node["lon"])) for node in nodes]
    distance_km = payload["distance_km"]
    duration_min = payload["duration_min"]

    rng = random.Random(seed)
    demands = [0] + [rng.randint(1, 5) for _ in range(n - 1)]
    service_times = [0] + [rng.randint(10, 25) for _ in range(n - 1)]

    # Planning horizon: 0 to 960 min (16 hours)
    time_windows = [(0, 1440)]
    for i in range(1, n):
        travel_from_depot = int(round(duration_min[0][i]))
        earliest = max(30, min(travel_from_depot - 30, 420))
        latest = min(940, max(earliest + 240, travel_from_depot + 360))
        time_windows.append((earliest, latest))

    # Heterogeneous fleet: 2 heavy trucks (0, 1), 2 vans (2, 3)
    vehicle_names = ["Kamion-1", "Kamion-2","Kamion-3", "Kombi-1", "Kombi-2", "Auto-1"]
    vehicle_capacities = [35, 35, 35, 24, 24, 16]
    vehicle_fixed_costs = [150, 150, 150, 75, 75, 50]
    vehicle_speed_factors = [1.25, 1.25, 1.25, 1.05, 1.05, 0.90]
    vehicle_cost_per_km = [1.8, 1.8, 1.8, 1.1, 1.1, 0.7]

    # Site dependencies: depot allows all; ~30% of hubs restrict to vans only
    restricted_cities = {"Sižje", "Špionica", "Ljubače", "Gornje Dubrave"}
    allowed_vehicles = [[0, 1, 2, 3, 4, 5]]
    for name in names[1:]:
        if name in restricted_cities or rng.random() < 0.2:
            allowed_vehicles.append([3, 4, 5])
        else:
            allowed_vehicles.append([0, 1, 2, 3, 4, 5])

    return BiHInstance(
        names=names,
        coords=coords,
        distance_km=distance_km,
        duration_min=duration_min,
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


if __name__ == "__main__":
    inst = load_bih_instance()
    print(f"Loaded {len(inst.names)} BiH nodes. Depot: {inst.names[0]}")
    for i, name in enumerate(inst.names):
        print(
            f"  [{i}] {name:12s} demand={inst.demands[i]:2d} "
            f"TW={inst.time_windows[i]} allowed={inst.allowed_vehicles[i]}"
        )
