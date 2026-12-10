"""Unit tests for the FastAPI application defined in app/main.py."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import app

client = TestClient(app)


# Réinitialise les données avant chaque test.
@pytest.fixture(autouse=True)
def reset_items(monkeypatch):
    """Give every test a fresh copy of the in-memory items."""
    monkeypatch.setattr(
        main, "ITEMS", {1: {"name": "Item 1"}, 2: {"name": "Item 2"}}
    )
    monkeypatch.setattr(main, "API_KEY", "mysecretkey")


# ---------- /subtract ----------

# Teste plusieurs soustractions correctes.
@pytest.mark.parametrize(
    "a, b, expected",
    [
        (10, 4, 6),
        (4, 10, -6),
        (10, 0, 10),
        (10, 10, 0),
        (0, 0, 0),
        (-5, -3, -2),
        (-5, 3, -8),
        (5, -3, 8),
    ]
)
def test_subtract_valid_cases(a, b, expected):
    """Test subtraction with valid integers."""
    response = client.get("/subtract", params={"a": a, "b": b})

    assert response.status_code == 200
    assert response.json() == {"result": expected}


# Teste les paramètres manquants ou invalides.
@pytest.mark.parametrize(
    "params",
    [
        {"a": 10},
        {"b": 4},
        {},
        {"a": "abc", "b": 4},
        {"a": 10, "b": "xyz"},
    ]
)
def test_subtract_invalid_cases(params):
    """Test subtraction with missing or invalid parameters."""
    response = client.get("/subtract", params=params)

    assert response.status_code == 422


# ---------- / ----------

# Vérifie la route /.
def test_read_root():
    """Test the root endpoint."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "it works !"}


# ---------- get_ip and /greeting ----------

# Teste la récupération de l'IP avec un socket simulé.
def test_get_ip():
    """Test get_ip with a mocked socket."""
    fake_socket = MagicMock()
    fake_socket.getsockname.return_value = ("192.168.1.10", 12345)

    with patch("app.main.socket.socket", return_value=fake_socket):
        assert main.get_ip() == "192.168.1.10"

    fake_socket.connect.assert_called_once_with(("8.8.8.8", 80))
    fake_socket.close.assert_called_once()


# Vérifie le message de bienvenue.
def test_greeting():
    """Test the greeting endpoint with a mocked IP."""
    with patch("app.main.get_ip", return_value="1.2.3.4"):
        response = client.get("/greeting", params={"name": "Ibtihel"})

    data = response.json()

    assert response.status_code == 200
    assert data["message"] == "Hello, Ibtihel"
    assert data["IP"] == "1.2.3.4"
    assert data["developer"] == "Dev2"
    assert "hostname" in data


# ---------- /addition and /multiply ----------

# Vérifie l'addition.
def test_addition():
    """Test addition."""
    response = client.get("/addition", params={"a": 2, "b": 3})

    assert response.status_code == 200
    assert response.json()["result a+b="] == 5


# Vérifie la multiplication.
def test_multiply():
    """Test multiplication."""
    response = client.post("/multiply", params={"a": 4, "b": 3})

    assert response.status_code == 200
    assert response.json()["result a*b="] == 12


# ---------- /divide ----------

# Vérifie une division correcte.
def test_divide_valid():
    """Test division with a non-zero divisor."""
    response = client.post("/divide", json={"a": 10, "b": 4})

    assert response.status_code == 200
    assert response.json()["result a/b="] == 2.5


# Vérifie la gestion de la division par zéro.
def test_divide_by_zero():
    """Test division by zero."""
    response = client.post("/divide", json={"a": 10, "b": 0})

    assert response.status_code == 400
    assert response.json()["detail"] == "Division by zero is not allowed"


# ---------- /update/{item_id} ----------

# Vérifie la modification d'un élément.
def test_update_item_success():
    """Test updating an existing item."""
    response = client.put("/update/1", json={"name": "Renamed"})

    assert response.status_code == 200
    assert response.json()["item"] == {"name": "Renamed"}


# Vérifie le cas où l'élément n'existe pas.
def test_update_item_not_found():
    """Test updating a non-existing item."""
    response = client.put("/update/99", json={"name": "Nope"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


# ---------- /remove/{item_id} ----------

# Vérifie la suppression d'un élément.
def test_remove_item_success():
    """Test removing an existing item."""
    response = client.delete("/remove/1")

    assert response.status_code == 200
    assert response.json()["item"] == {"name": "Item 1"}
    assert 1 not in main.ITEMS


# Vérifie le cas où l'élément n'existe pas.
def test_remove_item_not_found():
    """Test removing a non-existing item."""
    response = client.delete("/remove/99")

    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


# ---------- /secure ----------

# Vérifie une clé API correcte.
def test_secure_valid_api_key():
    """Test secure endpoint with a valid API key."""
    response = client.get(
        "/secure",
        headers={"api-key": "mysecretkey"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "message": "Welcome to the secure endpoint!"
    }


# Vérifie une clé API incorrecte.
def test_secure_invalid_api_key():
    """Test secure endpoint with an invalid API key."""
    response = client.get(
        "/secure",
        headers={"api-key": "wrongkey"}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Unauthorized"


# Vérifie l'absence de clé API.
def test_secure_missing_api_key():
    """Test secure endpoint without an API key."""
    response = client.get("/secure")

    assert response.status_code == 422


# Vérifie la présence des en-têtes de sécurité.
def test_security_headers():
    """Test that security headers are present."""
    response = client.get("/")

    assert "max-age" in response.headers["Strict-Transport-Security"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"


# ---------- /metrics ----------

# Vérifie que /metrics expose les métriques Prometheus des requêtes reçues.
def test_metrics_endpoint():
    """Test that /metrics exposes Prometheus metrics after a request."""
    client.get("/addition", params={"a": 1, "b": 2})

    response = client.get("/metrics")
    body = response.text

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert "http_requests_total" in body
    assert 'handler="/addition"' in body
    assert "http_request_duration_seconds" in body
    assert 'handler="/metrics"' not in body
