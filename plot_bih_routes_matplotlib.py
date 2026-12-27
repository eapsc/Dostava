import matplotlib.pyplot as plt
from data import load_bih_instance
from solver import solve_hvrptw_sd

COLORS = ["tab:red", "tab:blue", "tab:green", "tab:purple", "tab:orange"]


def save_static_route_plot(seed: int = 42, out_png: str = "bih_routes.png") -> None:
    inst = load_bih_instance(seed=seed)
    res = solve_hvrptw_sd(inst, time_limit_sec=10, allow_drop_penalty=100_000)

    fig, ax = plt.subplots(figsize=(9, 7))

    for v_idx, route in enumerate(res.routes):
        if not route:
            continue
        lats = [inst.coords[n][0] for n in route]
        lons = [inst.coords[n][1] for n in route]
        label = f"{inst.vehicle_names[v_idx]}: " + " -> ".join(inst.names[n] for n in route)
        ax.plot(
            lons,
            lats,
            marker="o",
            linewidth=2.2,
            color=COLORS[v_idx % len(COLORS)],
            label=label,
        )

    for idx, (name, (lat, lon)) in enumerate(zip(inst.names, inst.coords)):
        is_depot = idx == 0
        ax.scatter(
            lon,
            lat,
            s=140 if is_depot else 60,
            c="gold" if is_depot else "white",
            edgecolors="black",
            zorder=5,
        )
        offset_y = 0.05 if idx % 2 == 0 else -0.09
        ax.annotate(
            f"{'DEPOT: ' if is_depot else ''}{name}",
            (lon, lat + offset_y),
            ha="center",
            fontsize=8.5,
            fontweight="bold" if is_depot else "normal",
        )

    ax.set_title("BiH HVRPTW-SD Routes (OR-Tools)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="best", fontsize=7.5)
    plt.tight_layout()
    plt.savefig(out_png, dpi=200)
    print(f"Saved {out_png}")


if __name__ == "__main__":
    save_static_route_plot()