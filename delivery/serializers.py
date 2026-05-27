"""
delivery/serializers.py
-----------------------
DRF serializers for request validation and response shaping.
"""

from rest_framework import serializers


# ---------------------------------------------------------------------------
# Input serializers
# ---------------------------------------------------------------------------

class WarehouseSerializer(serializers.Serializer):
    """Accepts a warehouse in list form: {"id": "W1", "location": [0, 0]}."""
    id = serializers.CharField()
    location = serializers.ListField(child=serializers.FloatField(), min_length=2, max_length=2)


class AgentSerializer(serializers.Serializer):
    """Accepts an agent in list form: {"id": "A1", "location": [5, 5]}."""
    id = serializers.CharField()
    location = serializers.ListField(child=serializers.FloatField(), min_length=2, max_length=2)


class PackageSerializer(serializers.Serializer):
    """
    Accepts packages in both shapes:
      - {"id": "P1", "warehouse": "W1", "destination": [30, 40]}    (assignment format)
      - {"id": "P1", "warehouse_id": "W1", "destination": [30, 40]} (base_case format)
    """
    id = serializers.CharField()
    warehouse = serializers.CharField(required=False, allow_null=True)
    warehouse_id = serializers.CharField(required=False, allow_null=True)
    destination = serializers.ListField(child=serializers.FloatField(), min_length=2, max_length=2)

    def validate(self, attrs):
        if not attrs.get("warehouse") and not attrs.get("warehouse_id"):
            raise serializers.ValidationError(
                "Each package must have either 'warehouse' or 'warehouse_id'."
            )
        return attrs


class SimulationInputSerializer(serializers.Serializer):
    """
    Full simulation input.  Warehouses and agents can be passed as:
      - a dict  {"W1": [0,0], ...}
      - a list  [{"id": "W1", "location": [0,0]}, ...]
    """
    warehouses = serializers.JSONField()
    agents = serializers.JSONField()
    packages = PackageSerializer(many=True)
    delay = serializers.BooleanField(default=False, required=False)

    def validate_warehouses(self, value):
        if isinstance(value, dict):
            for wid, loc in value.items():
                if not isinstance(loc, (list, tuple)) or len(loc) != 2:
                    raise serializers.ValidationError(
                        f"Warehouse '{wid}' location must be [x, y]."
                    )
        elif isinstance(value, list):
            for w in value:
                if "id" not in w or "location" not in w:
                    raise serializers.ValidationError(
                        "Each warehouse must have 'id' and 'location'."
                    )
        else:
            raise serializers.ValidationError("'warehouses' must be a dict or list.")
        return value

    def validate_agents(self, value):
        if isinstance(value, dict):
            for aid, loc in value.items():
                if not isinstance(loc, (list, tuple)) or len(loc) != 2:
                    raise serializers.ValidationError(
                        f"Agent '{aid}' location must be [x, y]."
                    )
        elif isinstance(value, list):
            for a in value:
                if "id" not in a or "location" not in a:
                    raise serializers.ValidationError(
                        "Each agent must have 'id' and 'location'."
                    )
        else:
            raise serializers.ValidationError("'agents' must be a dict or list.")
        return value


# ---------------------------------------------------------------------------
# Output serializers  (used only for documentation / schema generation)
# ---------------------------------------------------------------------------

class AgentReportSerializer(serializers.Serializer):
    packages_delivered = serializers.IntegerField()
    total_distance = serializers.FloatField()
    efficiency = serializers.FloatField()
    total_delay_minutes = serializers.IntegerField(required=False)


class DeliveryLogEntrySerializer(serializers.Serializer):
    agent_id = serializers.CharField()
    package_id = serializers.CharField()
    warehouse_id = serializers.CharField()
    dist_to_warehouse = serializers.FloatField()
    dist_to_destination = serializers.FloatField()
    trip_distance = serializers.FloatField()
    delay_minutes = serializers.IntegerField()
