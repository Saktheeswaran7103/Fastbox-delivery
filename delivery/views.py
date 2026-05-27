"""
delivery/views.py
-----------------
DRF API views for the FastBox delivery simulation system.

Endpoints
---------
POST /api/simulate/         – run simulation from JSON body
POST /api/simulate/file/    – run simulation from uploaded JSON file
GET  /api/simulate/example/ – return base_case.json as a ready-to-use example
"""

import json
import os

from rest_framework import status
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import SimulationInputSerializer
from .simulator import run_simulation, load_json_file


# Path to the bundled example file
BASE_CASE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "base_case.json")


class SimulateView(APIView):
    """
    POST /api/simulate/

    Accepts the full simulation payload as a JSON body and returns the
    simulation report, agent assignments, and per-delivery log.

    Request body (both warehouse/agent shapes are supported):
    {
        "warehouses": {"W1": [0,0], "W2": [50,75], "W3": [100,25]},
        "agents":     {"A1": [5,5],  "A2": [60,60],"A3": [95,30]},
        "packages": [
            {"id": "P1", "warehouse": "W1", "destination": [30, 40]},
            ...
        ],
        "delay": false   // optional – enables random delivery delays (bonus)
    }

    Response:
    {
        "report": {
            "A1": {"packages_delivered": 2, "total_distance": 85.32, "efficiency": 42.66},
            ...
            "best_agent": "A1"
        },
        "assignments":   {"A1": ["P1","P4"], ...},
        "delivery_log":  [{...}, ...]
    }
    """

    parser_classes = [JSONParser]

    def post(self, request):
        serializer = SimulationInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"error": "Invalid input.", "details": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        validated = serializer.validated_data
        delay = validated.get("delay", False)

        # Re-assemble raw dict for the simulator (it handles both shapes)
        raw_data = {
            "warehouses": validated["warehouses"],
            "agents": validated["agents"],
            "packages": [
                {k: v for k, v in pkg.items() if v is not None}
                for pkg in validated["packages"]
            ],
        }

        result = run_simulation(raw_data, delay=delay)
        return Response(result, status=status.HTTP_200_OK)


class SimulateFileView(APIView):
    """
    POST /api/simulate/file/

    Accepts a JSON file upload (multipart/form-data) and runs the simulation.

    Form fields:
      - file  : the .json file
      - delay : (optional) "true" / "false"

    This endpoint is useful for testing with base_case.json or custom test files
    without having to copy-paste JSON into the request body.
    """

    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response(
                {"error": "No file uploaded. Send a JSON file with key 'file'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            raw_bytes = uploaded_file.read()
            data = json.loads(raw_bytes.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            return Response(
                {"error": f"Could not parse uploaded file as JSON: {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        delay_str = request.data.get("delay", "false")
        delay = str(delay_str).lower() in ("true", "1", "yes")

        result = run_simulation(data, delay=delay)
        return Response(result, status=status.HTTP_200_OK)


class ExampleInputView(APIView):
    """
    GET /api/simulate/example/

    Returns the bundled base_case.json so callers can copy it, modify it,
    and POST it back to /api/simulate/.
    """

    def get(self, request):
        if not os.path.exists(BASE_CASE_PATH):
            return Response(
                {"error": "Example file not found on server."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            data = load_json_file(BASE_CASE_PATH)
        except Exception as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {
                "description": (
                    "This is the base_case.json example. "
                    "POST it to /api/simulate/ to run the simulation."
                ),
                "example_payload": data,
            }
        )
