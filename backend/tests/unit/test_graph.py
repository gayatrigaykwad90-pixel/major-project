from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import register


def test_student_graph_endpoint_returns_node_and_edge_payload() -> None:
    email = f"graph-user-{uuid4().hex}@example.com"
    with TestClient(app) as client:
        account = register(client, email=email, full_name="Graph User")
        headers = account["headers"]

        result = client.get("/api/graph/student/1", headers=headers)

        assert result.status_code == 200
        payload = result.json()
        assert "nodes" in payload
        assert "edges" in payload
        assert isinstance(payload["nodes"], list)
        assert isinstance(payload["edges"], list)


def test_student_graph_endpoint_degrades_when_neo4j_is_unavailable() -> None:
    email = f"graph-user-2-{uuid4().hex}@example.com"
    with TestClient(app) as client:
        account = register(client, email=email, full_name="Graph User 2")
        headers = account["headers"]

        result = client.get("/api/graph/student/999", headers=headers)

        assert result.status_code == 200
        payload = result.json()
        assert payload == {"nodes": [], "edges": []}
