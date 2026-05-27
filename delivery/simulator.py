"""
delivery/simulator.py
---------------------
Core business logic for FastBox delivery simulation.

Responsibilities:
  - Parse input JSON (warehouses, agents, packages)
  - Assign each package to the nearest agent (Euclidean distance: agent → warehouse)
  - Simulate pickup → delivery trips and accumulate per-agent distances
  - Return a structured report dict
"""

import math
import json
import random
from typing import Any


# ---------------------------------------------------------------------------
# Distance helper
# ---------------------------------------------------------------------------

def euclidean(p1: list[float], p2: list[float]) -> float:
    """Return Euclidean distance between two 2-D points."""
    return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)


# ---------------------------------------------------------------------------
# Data normalisation
# ---------------------------------------------------------------------------

def normalise_input(data: dict) -> tuple[dict, dict, list[dict]]:
    """
    Accept either of the two JSON shapes described in the assignment:

    Shape A (assignment spec):
        warehouses: {"W1": [0,0], ...}
        agents:     {"A1": [5,5], ...}
        packages:   [{"id":"P1","warehouse":"W1","destination":[30,40]}, ...]

    Shape B (base_case.json):
        warehouses: [{"id":"W1","location":[0,0]}, ...]
        agents:     [{"id":"A1","location":[5,5]}, ...]
        packages:   [{"id":"P1","warehouse_id":"W1","destination":[30,40]}, ...]

    Returns:
        warehouses_map  – {id: [x,y]}
        agents_map      – {id: [x,y]}
        packages_list   – [{"id":…, "warehouse_id":…, "destination":[…]}]
    """
    raw_wh = data.get("warehouses", {})
    raw_ag = data.get("agents", {})
    raw_pk = data.get("packages", [])

    # Warehouses
    if isinstance(raw_wh, dict):
        warehouses_map = raw_wh  # {"W1": [0,0], ...}
    else:
        warehouses_map = {w["id"]: w["location"] for w in raw_wh}

    # Agents
    if isinstance(raw_ag, dict):
        agents_map = raw_ag  # {"A1": [5,5], ...}
    else:
        agents_map = {a["id"]: a["location"] for a in raw_ag}

    # Packages – normalise the warehouse key name
    packages_list = []
    for p in raw_pk:
        warehouse_id = p.get("warehouse") or p.get("warehouse_id")
        packages_list.append({
            "id": p["id"],
            "warehouse_id": warehouse_id,
            "destination": p["destination"],
        })

    return warehouses_map, agents_map, packages_list


# ---------------------------------------------------------------------------
# Assignment: nearest agent → warehouse
# ---------------------------------------------------------------------------

def assign_packages(
    warehouses: dict,
    agents: dict,
    packages: list[dict],
) -> dict[str, list[dict]]:
    """
    For every package, find the agent whose current starting location is
    closest to that package's warehouse.  Packages assigned to the same
    agent are collected in order.

    Returns:
        {agent_id: [package, ...]}
    """
    assignments: dict[str, list[dict]] = {aid: [] for aid in agents}

    for pkg in packages:
        wh_location = warehouses[pkg["warehouse_id"]]
        nearest_agent = min(
            agents.keys(),
            key=lambda aid: euclidean(agents[aid], wh_location),
        )
        assignments[nearest_agent].append(pkg)

    return assignments


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

def simulate(
    warehouses: dict,
    agents: dict,
    assignments: dict[str, list[dict]],
    delay: bool = False,
) -> tuple[dict[str, dict], list[dict]]:
    """
    Simulate one day of deliveries.

    Each agent:
      1. Starts at their initial location.
      2. For each assigned package:
         a. Travels from current position → warehouse (pickup).
         b. Travels from warehouse → destination (delivery).
         c. Current position becomes the destination.

    Optional *delay* mode (bonus): adds a random 0-5 minute delay per trip.

    Returns:
        agent_stats   – {agent_id: {packages_delivered, total_distance, efficiency, delay_minutes?}}
        delivery_log  – list of per-delivery records (for API detail responses)
    """
    agent_stats: dict[str, dict] = {}
    delivery_log: list[dict] = []

    for aid, packages in assignments.items():
        current_pos = list(agents[aid])
        total_dist = 0.0
        total_delay = 0

        for pkg in packages:
            wh_pos = warehouses[pkg["warehouse_id"]]
            dest_pos = pkg["destination"]

            dist_to_wh = euclidean(current_pos, wh_pos)
            dist_to_dest = euclidean(wh_pos, dest_pos)
            trip_dist = dist_to_wh + dist_to_dest
            total_dist += trip_dist

            delay_minutes = 0
            if delay:
                delay_minutes = random.randint(0, 5)
                total_delay += delay_minutes

            delivery_log.append({
                "agent_id": aid,
                "package_id": pkg["id"],
                "warehouse_id": pkg["warehouse_id"],
                "dist_to_warehouse": round(dist_to_wh, 4),
                "dist_to_destination": round(dist_to_dest, 4),
                "trip_distance": round(trip_dist, 4),
                "delay_minutes": delay_minutes,
            })

            current_pos = dest_pos  # agent stays at last delivery point

        n = len(packages)
        efficiency = round(total_dist / n, 4) if n > 0 else 0.0

        stats = {
            "packages_delivered": n,
            "total_distance": round(total_dist, 4),
            "efficiency": efficiency,
        }
        if delay:
            stats["total_delay_minutes"] = total_delay

        agent_stats[aid] = stats

    return agent_stats, delivery_log


# ---------------------------------------------------------------------------
# Report builder
# ---------------------------------------------------------------------------

def build_report(agent_stats: dict[str, dict]) -> dict[str, Any]:
    """
    Add a *best_agent* key (lowest efficiency = least distance per package).
    Agents with 0 packages are excluded from best-agent consideration.
    """
    eligible = {
        aid: s for aid, s in agent_stats.items() if s["packages_delivered"] > 0
    }

    if eligible:
        best_agent = min(eligible, key=lambda aid: eligible[aid]["efficiency"])
    else:
        best_agent = None

    report = dict(agent_stats)
    report["best_agent"] = best_agent
    return report


# ---------------------------------------------------------------------------
# Top-level entry point
# ---------------------------------------------------------------------------

def run_simulation(data: dict, delay: bool = False) -> dict[str, Any]:
    """
    Full pipeline: parse → assign → simulate → report.

    Args:
        data   – raw parsed JSON dict
        delay  – if True, apply random delivery delays (bonus feature)

    Returns:
        {
          "report":       {agent_id: {...}, "best_agent": "Ax"},
          "assignments":  {agent_id: [package_id, ...]},
          "delivery_log": [{...}, ...],
        }
    """
    warehouses, agents, packages = normalise_input(data)
    assignments = assign_packages(warehouses, agents, packages)
    agent_stats, delivery_log = simulate(warehouses, agents, assignments, delay=delay)
    report = build_report(agent_stats)

    # Summarise assignments as id lists for the API response
    assignment_summary = {
        aid: [p["id"] for p in pkgs] for aid, pkgs in assignments.items()
    }

    return {
        "report": report,
        "assignments": assignment_summary,
        "delivery_log": delivery_log,
    }


def load_json_file(path: str) -> dict:
    """Load and parse a JSON file from disk."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
