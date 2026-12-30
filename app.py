import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from data import BiHInstance, load_bih_instance
from sa_solver import SAConfig, solve_simulated_annealing
from solver import solve_hvrptw_sd

st.set_page_config(page_title="Distribucija robe", layout="wide")
st.title("Distribucija robe po BiH")

COLORS = ["red", "blue", "green", "purple", "orange", "yellow"]

seed = int(st.sidebar.number_input("Seed", min_value=1, max_value=9999, value=42))
time_limit = int(st.sidebar.slider("Limit (s)", min_value=3, max_value=60, value=15))
map_alg = st.sidebar.selectbox("Mapa", ["OR-Tools", "Simulirano taljenje"])

inst: BiHInstance = load_bih_instance(seed=seed)

if st.button("Pokreni"):
    st.session_state["res_ort"] = solve_hvrptw_sd(
        inst, time_limit_sec=time_limit, allow_drop_penalty=100_000_000
    )
    st.session_state["res_sa"] = solve_simulated_annealing(
        inst, SAConfig(time_limit_sec=float(time_limit), seed=seed)
    )

res_ort = st.session_state.get("res_ort")
res_sa = st.session_state.get("res_sa")

if res_ort and res_sa:
    col1, col2 = st.columns(2)
    for col, title, r in [(col1, "OR-Tools", res_ort), (col2, "Simulirano taljenje", res_sa)]:
        with col:
            st.subheader(title)
            used = sum(1 for route in r.routes if len(route) > 2)
            st.write(
                f"Dopustivo: {r.validation.feasible} | "
                f"Usluženo: {r.validation.served_customers}/{len(inst.names) - 1} | "
                f"Vozila: {used}/{len(inst.vehicle_names)} | "
                f"Km: {r.validation.total_distance_km:.2f} | "
                f"Trošak: {r.validation.total_cost:.2f} KM"
            )
            if r.validation.violations:
                st.error("\n".join(r.validation.violations))

            rows = []
            for v_idx, route in enumerate(r.routes):
                if len(route) <= 2:
                    continue
                times = r.arrival_times[v_idx] if v_idx < len(r.arrival_times) else []
                for pos, node in enumerate(route):
                    if node == 0:
                        continue
                    arr = times[pos] if pos < len(times) else None
                    tw_s, tw_e = inst.time_windows[node]
                    rows.append({
                        "Vozilo": inst.vehicle_names[v_idx],
                        "Market": inst.names[node],
                        "Dolazak": round(arr, 1) if arr is not None else "-",
                        "TW": f"{tw_s}-{tw_e}",
                    })
            if rows:
                st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    active = res_ort if map_alg == "OR-Tools" else res_sa
    m = folium.Map(location=inst.coords[0], zoom_start=7)

    for idx, (name, (lat, lon)) in enumerate(zip(inst.names, inst.coords)):
        folium.CircleMarker(
            location=(lat, lon),
            radius=7 if idx == 0 else 4,
            color="black",
            fill=True,
            fill_color="gold" if idx == 0 else "white",
            popup=name,
        ).add_to(m)

    for v_idx, route in enumerate(active.routes):
        if len(route) < 2:
            continue
        pts = [inst.coords[n] for n in route]
        folium.PolyLine(
            pts,
            color=COLORS[v_idx % len(COLORS)],
            weight=4,
            tooltip=inst.vehicle_names[v_idx],
        ).add_to(m)

    st_folium(m, width=1100, height=500, key="mapa_rute")
