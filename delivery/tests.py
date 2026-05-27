"""
delivery/tests.py
-----------------
Unit & integration tests for the FastBox delivery simulation system.

Run with:
    python manage.py test delivery
"""

import json
import math
from io import BytesIO

from django.test import TestCase
from rest_framework.test import APITestCase
from rest_framework import status

from .simulator import (
    euclidean,
    normalise_input,
    assign_packages,
    simulate,
    build_report,
    run_simulation,
)


# ---------------------------------------------------------------------------
# Helper data
# ---------------------------------------------------------------------------

BASE_CASE_DICT = {
    "warehouses": [
        {"id": "W1", "location": [0, 0]},
        {"id": "W2", "location": [50, 75]},
        {"id": "W3", "location": [100, 25]},
    ],
    "agents": [
        {"id": "A1", "location": [5, 5]},
        {"id": "A2", "location": [60, 60]},
        {"id": "A3", "location": [95, 30]},
    ],
    "packages": [
        {"id": "P1", "warehouse_id": "W1", "destination": [30, 40]},
        {"id": "P2", "warehouse_id": "W2", "destination": [70, 90]},
        {"id": "P3", "warehouse_id": "W3", "destination": [105, 20]},
        {"id": "P4", "warehouse_id": "W1", "destination": [10, 10]},
        {"id": "P5", "warehouse_id": "W2", "destination": [40, 80]},
    ],
}

ASSIGNMENT_SPEC_DICT = {
    "warehouses": {"W1": [0, 0], "W2": [50, 75], "W3": [100, 25]},
    "agents": {"A1": [5, 5], "A2": [60, 60], "A3": [95, 30]},
    "packages": [
        {"id": "P1", "warehouse": "W1", "destination": [30, 40]},
        {"id": "P2", "warehouse": "W2", "destination": [70, 90]},
        {"id": "P3", "warehouse": "W3", "destination": [105, 20]},
        {"id": "P4", "warehouse": "W1", "destination": [10, 10]},
        {"id": "P5", "warehouse": "W2", "destination": [40, 80]},
    ],
}


# ---------------------------------------------------------------------------
# Unit tests – simulator core
# ---------------------------------------------------------------------------

class EuclideanTests(TestCase):

    def test_same_point(self):
        self.assertAlmostEqual(euclidean([0, 0], [0, 0]), 0.0)

    def test_horizontal(self):
        self.assertAlmostEqual(euclidean([0, 0], [3, 0]), 3.0)

    def test_vertical(self):
        self.assertAlmostEqual(euclidean([0, 0], [0, 4]), 4.0)

    def test_diagonal_3_4_5(self):
        self.assertAlmostEqual(euclidean([0, 0], [3, 4]), 5.0)

    def test_negative_coords(self):
        self.assertAlmostEqual(euclidean([-1, -1], [2, 3]), 5.0)


class NormaliseInputTests(TestCase):

    def test_base_case_shape(self):
        wh, ag, pk = normalise_input(BASE_CASE_DICT)
        self.assertIn("W1", wh)
        self.assertEqual(wh["W1"], [0, 0])
        self.assertIn("A1", ag)
        self.assertEqual(ag["A1"], [5, 5])
        self.assertEqual(len(pk), 5)
        self.assertTrue(all("warehouse_id" in p for p in pk))

    def test_assignment_spec_shape(self):
        wh, ag, pk = normalise_input(ASSIGNMENT_SPEC_DICT)
        self.assertIn("W2", wh)
        self.assertEqual(wh["W2"], [50, 75])
        self.assertEqual(len(pk), 5)

    def test_both_shapes_produce_same_result(self):
        wh_a, ag_a, pk_a = normalise_input(BASE_CASE_DICT)
        wh_b, ag_b, pk_b = normalise_input(ASSIGNMENT_SPEC_DICT)
        self.assertEqual(wh_a, wh_b)
        self.assertEqual(ag_a, ag_b)
        self.assertEqual(
            sorted(p["warehouse_id"] for p in pk_a),
            sorted(p["warehouse_id"] for p in pk_b),
        )


class AssignPackagesTests(TestCase):

    def setUp(self):
        self.wh, self.ag, self.pk = normalise_input(BASE_CASE_DICT)

    def test_all_packages_assigned(self):
        assignments = assign_packages(self.wh, self.ag, self.pk)
        total_assigned = sum(len(v) for v in assignments.values())
        self.assertEqual(total_assigned, len(self.pk))

    def test_nearest_agent_to_w1(self):
        # W1 is at [0,0]; A1 is at [5,5], A2 at [60,60], A3 at [95,30]
        # dist A1→W1 ≈ 7.07, A2→W1 ≈ 84.85, A3→W1 ≈ 95.07  → A1 is nearest
        assignments = assign_packages(self.wh, self.ag, self.pk)
        w1_pkgs = [p["id"] for p in assignments["A1"] if p["warehouse_id"] == "W1"]
        self.assertTrue(len(w1_pkgs) > 0, "A1 should be assigned W1 packages")

    def test_nearest_agent_to_w3(self):
        # W3 at [100,25]; A3 at [95,30] → dist ≈ 7.07 (nearest)
        assignments = assign_packages(self.wh, self.ag, self.pk)
        w3_pkgs = [p["id"] for p in assignments["A3"] if p["warehouse_id"] == "W3"]
        self.assertTrue(len(w3_pkgs) > 0, "A3 should be assigned W3 packages")

    def test_agent_keys_present(self):
        assignments = assign_packages(self.wh, self.ag, self.pk)
        self.assertEqual(set(assignments.keys()), set(self.ag.keys()))


class SimulateTests(TestCase):

    def setUp(self):
        self.wh, self.ag, self.pk = normalise_input(BASE_CASE_DICT)
        self.assignments = assign_packages(self.wh, self.ag, self.pk)

    def test_total_packages_match(self):
        stats, log = simulate(self.wh, self.ag, self.assignments)
        total = sum(s["packages_delivered"] for s in stats.values())
        self.assertEqual(total, len(self.pk))

    def test_all_agents_have_stats(self):
        stats, _ = simulate(self.wh, self.ag, self.assignments)
        self.assertEqual(set(stats.keys()), set(self.ag.keys()))

    def test_distances_are_non_negative(self):
        stats, log = simulate(self.wh, self.ag, self.assignments)
        for s in stats.values():
            self.assertGreaterEqual(s["total_distance"], 0)

    def test_efficiency_equals_dist_over_packages(self):
        stats, _ = simulate(self.wh, self.ag, self.assignments)
        for aid, s in stats.items():
            if s["packages_delivered"] > 0:
                expected = s["total_distance"] / s["packages_delivered"]
                self.assertAlmostEqual(s["efficiency"], expected, places=3)

    def test_delivery_log_length(self):
        _, log = simulate(self.wh, self.ag, self.assignments)
        self.assertEqual(len(log), len(self.pk))

    def test_delay_flag_adds_delay_key(self):
        stats, _ = simulate(self.wh, self.ag, self.assignments, delay=True)
        for s in stats.values():
            self.assertIn("total_delay_minutes", s)

    def test_no_delay_flag_omits_delay_key(self):
        stats, _ = simulate(self.wh, self.ag, self.assignments, delay=False)
        for s in stats.values():
            self.assertNotIn("total_delay_minutes", s)


class BuildReportTests(TestCase):

    def test_best_agent_present(self):
        stats = {
            "A1": {"packages_delivered": 2, "total_distance": 80.0, "efficiency": 40.0},
            "A2": {"packages_delivered": 2, "total_distance": 120.0, "efficiency": 60.0},
            "A3": {"packages_delivered": 1, "total_distance": 50.0, "efficiency": 50.0},
        }
        report = build_report(stats)
        self.assertEqual(report["best_agent"], "A1")

    def test_best_agent_lowest_efficiency(self):
        stats = {
            "A1": {"packages_delivered": 1, "total_distance": 10.0, "efficiency": 10.0},
            "A2": {"packages_delivered": 1, "total_distance": 5.0, "efficiency": 5.0},
        }
        report = build_report(stats)
        self.assertEqual(report["best_agent"], "A2")

    def test_agent_with_zero_packages_not_best(self):
        stats = {
            "A1": {"packages_delivered": 0, "total_distance": 0.0, "efficiency": 0.0},
            "A2": {"packages_delivered": 2, "total_distance": 60.0, "efficiency": 30.0},
        }
        report = build_report(stats)
        self.assertEqual(report["best_agent"], "A2")


class RunSimulationTests(TestCase):

    def test_base_case_end_to_end(self):
        result = run_simulation(BASE_CASE_DICT)
        self.assertIn("report", result)
        self.assertIn("assignments", result)
        self.assertIn("delivery_log", result)
        self.assertIn("best_agent", result["report"])
        total = sum(
            v["packages_delivered"]
            for k, v in result["report"].items()
            if k != "best_agent"
        )
        self.assertEqual(total, 5)

    def test_assignment_spec_end_to_end(self):
        result = run_simulation(ASSIGNMENT_SPEC_DICT)
        self.assertIn("best_agent", result["report"])

    def test_single_agent_single_package(self):
        data = {
            "warehouses": {"W1": [0, 0]},
            "agents": {"A1": [0, 0]},
            "packages": [{"id": "P1", "warehouse": "W1", "destination": [3, 4]}],
        }
        result = run_simulation(data)
        # Agent starts at [0,0] = W1; dist to W1 = 0, dist to dest = 5
        self.assertAlmostEqual(result["report"]["A1"]["total_distance"], 5.0)
        self.assertEqual(result["report"]["best_agent"], "A1")


# ---------------------------------------------------------------------------
# API integration tests
# ---------------------------------------------------------------------------

class SimulateAPITests(APITestCase):

    def test_post_json_body_base_case_shape(self):
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(BASE_CASE_DICT),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = resp.json()
        self.assertIn("report", data)
        self.assertIn("best_agent", data["report"])

    def test_post_json_body_assignment_spec_shape(self):
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(ASSIGNMENT_SPEC_DICT),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_total_packages_equals_five(self):
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(BASE_CASE_DICT),
            content_type="application/json",
        )
        report = resp.json()["report"]
        total = sum(v["packages_delivered"] for k, v in report.items() if k != "best_agent")
        self.assertEqual(total, 5)

    def test_post_missing_packages_returns_400(self):
        bad = {"warehouses": {"W1": [0, 0]}, "agents": {"A1": [0, 0]}}
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(bad),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_post_missing_warehouse_key_returns_400(self):
        bad = {
            "warehouses": {"W1": [0, 0]},
            "agents": {"A1": [0, 0]},
            "packages": [{"id": "P1", "destination": [1, 1]}],  # no warehouse key
        }
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(bad),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delay_flag(self):
        payload = dict(BASE_CASE_DICT, delay=True)
        resp = self.client.post(
            "/api/simulate/",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        report = resp.json()["report"]
        for k, v in report.items():
            if k != "best_agent":
                self.assertIn("total_delay_minutes", v)

    def test_example_endpoint(self):
        resp = self.client.get("/api/simulate/example/")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("example_payload", resp.json())

    def test_file_upload_endpoint(self):
        file_bytes = json.dumps(BASE_CASE_DICT).encode("utf-8")
        resp = self.client.post(
            "/api/simulate/file/",
            data={"file": BytesIO(file_bytes)},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("report", resp.json())

    def test_file_upload_invalid_json(self):
        resp = self.client.post(
            "/api/simulate/file/",
            data={"file": BytesIO(b"not json {{")},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
