# FastBox Delivery System — DRF Implementation

A Django REST Framework implementation of the **FastBox Mystery Delivery System** assignment.

---

## Project Structure

```
fastbox_delivery/
├── fastbox_delivery/        # Django project settings & routing
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── delivery/                # Main app
│   ├── simulator.py         # Core business logic (parse → assign → simulate → report)
│   ├── serializers.py       # DRF input/output serializers
│   ├── views.py             # API views
│   ├── urls.py              # App URL patterns
│   ├── tests.py             # Unit + integration tests
│   └── fixtures/
│       └── base_case.json   # Bundled test input
├── manage.py
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Apply migrations (creates SQLite DB)

```bash
python manage.py migrate
```

### 3. Run the development server

```bash
python manage.py runserver
```

Server starts at **http://127.0.0.1:8000/**

---

## API Endpoints

### `POST /api/simulate/`
Run simulation from a JSON body.

**Supports both JSON shapes:**

**Shape A (assignment spec):**
```json
{
  "warehouses": {"W1": [0,0], "W2": [50,75], "W3": [100,25]},
  "agents":     {"A1": [5,5], "A2": [60,60], "A3": [95,30]},
  "packages": [
    {"id": "P1", "warehouse": "W1", "destination": [30, 40]},
    {"id": "P2", "warehouse": "W2", "destination": [70, 90]},
    {"id": "P3", "warehouse": "W3", "destination": [105, 20]},
    {"id": "P4", "warehouse": "W1", "destination": [10, 10]},
    {"id": "P5", "warehouse": "W2", "destination": [40, 80]}
  ],
  "delay": false
}
```

**Shape B (base_case.json list format):**
```json
{
  "warehouses": [
    {"id": "W1", "location": [0, 0]},
    {"id": "W2", "location": [50, 75]},
    {"id": "W3", "location": [100, 25]}
  ],
  "agents": [
    {"id": "A1", "location": [5, 5]},
    {"id": "A2", "location": [60, 60]},
    {"id": "A3", "location": [95, 30]}
  ],
  "packages": [
    {"id": "P1", "warehouse_id": "W1", "destination": [30, 40]},
    ...
  ]
}
```

**Response:**
```json
{
  "report": {
    "A1": {"packages_delivered": 2, "total_distance": 85.32, "efficiency": 42.66},
    "A2": {"packages_delivered": 2, "total_distance": 120.12, "efficiency": 60.06},
    "A3": {"packages_delivered": 1, "total_distance": 50.00, "efficiency": 50.00},
    "best_agent": "A1"
  },
  "assignments": {
    "A1": ["P1", "P4"],
    "A2": ["P2", "P5"],
    "A3": ["P3"]
  },
  "delivery_log": [
    {
      "agent_id": "A1",
      "package_id": "P1",
      "warehouse_id": "W1",
      "dist_to_warehouse": 7.071,
      "dist_to_destination": 50.0,
      "trip_distance": 57.071,
      "delay_minutes": 0
    },
    ...
  ]
}
```

---

### `POST /api/simulate/file/`
Upload a JSON file instead of sending a body.

```bash
curl -X POST http://127.0.0.1:8000/api/simulate/file/ \
     -F "file=@base_case.json" \
     -F "delay=false"
```

---

### `GET /api/simulate/example/`
Returns the bundled `base_case.json` as a ready-to-copy example payload.

```bash
curl http://127.0.0.1:8000/api/simulate/example/
```

---

## Bonus Features

| Feature | How to enable |
|---|---|
| Random delivery delays | Set `"delay": true` in the request body |
| File upload support | Use `POST /api/simulate/file/` |
| Both JSON input shapes | Automatic — both dict and list formats work |

---

## Running Tests

```bash
python manage.py test delivery
```

Tests cover:
- `euclidean()` distance calculation
- Input normalisation (both JSON shapes)
- Agent assignment (nearest-agent logic)
- Distance & efficiency computation
- Report generation (best_agent selection)
- All three API endpoints (JSON body, file upload, example)
- Error cases (missing fields, invalid JSON)

---

## Algorithm

### 1. Package Assignment
Each package is assigned to the **nearest agent** by Euclidean distance from the agent's starting location to the package's warehouse:

```
distance = sqrt((x2 - x1)² + (y2 - y1)²)
```

### 2. Delivery Simulation
For each agent, for each assigned package (in assignment order):
```
trip_distance = dist(current_pos → warehouse) + dist(warehouse → destination)
total_distance += trip_distance
current_pos = destination  ← agent stays at last delivery point
```

### 3. Efficiency
```
efficiency = total_distance / packages_delivered
```

### 4. Best Agent
The agent with the **lowest efficiency score** (least distance per package).

---

## Testing with curl

```bash
# Run with base_case shape
curl -X POST http://127.0.0.1:8000/api/simulate/ \
  -H "Content-Type: application/json" \
  -d '{
    "warehouses": {"W1": [0,0], "W2": [50,75], "W3": [100,25]},
    "agents": {"A1": [5,5], "A2": [60,60], "A3": [95,30]},
    "packages": [
      {"id": "P1", "warehouse": "W1", "destination": [30, 40]},
      {"id": "P2", "warehouse": "W2", "destination": [70, 90]},
      {"id": "P3", "warehouse": "W3", "destination": [105, 20]},
      {"id": "P4", "warehouse": "W1", "destination": [10, 10]},
      {"id": "P5", "warehouse": "W2", "destination": [40, 80]}
    ]
  }'

# Upload base_case.json file
curl -X POST http://127.0.0.1:8000/api/simulate/file/ \
     -F "file=@delivery/fixtures/base_case.json"
```
