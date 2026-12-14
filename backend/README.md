# BlueCity Backend

FastAPI backend for traffic analysis and route optimization with edge removal capabilities and research-based OD pair sampling.

## Features

- 🚗 **Route Calculation**: Calculate shortest paths between origin-destination pairs
- 📊 **Impact Analysis**: Analyze the impact of network modifications on traffic
- 🔬 **Research-Based Sampling**: Generate realistic OD pairs using betweenness centrality and lognormal trip distribution
- ⚡ **Performance Optimized**: Uses igraph for fast graph computations
- 📈 **Congestion Modeling**: Models traffic congestion effects on travel times

## Setup

```bash
# Install dependencies with uv
uv sync

# Run the development server. Without ENVIRONMENT=development the backend
# wants an API_KEY and does not start.
ENVIRONMENT=development uv run python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

API documentation (Swagger UI), in development only: `http://localhost:8000/docs`

## The model

What the backend computes, with the formulas and the limitations, is in
[docs/routing-model.md](../docs/routing-model.md): the demand sampling, the
routing, the BPR congestion model, betweenness centrality, the CO₂ model and
the three scenario modes.

## API Endpoints

- `GET /` - Health check
- `GET /health` - Health status
- `GET /api/v1/routes/graph-info` - Get graph statistics
- `POST /api/v1/routes/calculate` - Calculate shortest paths
- `POST /api/v1/routes/recalculate` - Recalculate paths with network modifications
- `POST /api/v1/routes/random-pairs` - Generate random OD pairs (simple or research-based)
- `POST /api/v1/areas` - Build an area (a circle or communes) from the Swiss store
- `GET /api/v1/areas/{area_id}/edges` - The streets of an area, for the map

## Usage Examples

### Calculate Routes

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/routes/calculate",
    json={
        "pairs": [
            {"origin": 123456, "destination": 789012},
            {"origin": 345678, "destination": 901234}
        ],
        "weight": "travel_time",
        "include_geometry": True
    }
)

print(response.json())
```

### Generate Research-Based OD Pairs

```python
import requests

response = requests.post(
    "http://localhost:8000/api/v1/routes/random-pairs",
    json={
        "count": 100,
        "sampling_method": "research",
        "seed": 42,
        "sampling_config": {
            "n_nodes_preprocess": 1000,
            "daily_km_driven": 1250000
        }
    }
)

pairs = response.json()
```

### Recalculate with Network Modifications

```python
import requests

# Recalculate routes after removing an edge
response = requests.post(
    "http://localhost:8000/api/v1/routes/recalculate",
    json={
        "edge_modifications": [
            {"u": 123, "v": 456, "action": "remove"}
        ],
        "resample_od_pairs": False  # Set to True to resample OD pairs
    }
)

result = response.json()
print(f"Affected routes: {result['impact_statistics']['affected_routes']}")
```

## Development

```bash
# Run tests
uv run pytest

# Test node sampling integration
uv run python scripts/test_node_sampling.py

# Format code
make format

# Lint code
make lint

# Type check
uv run mypy app
```
