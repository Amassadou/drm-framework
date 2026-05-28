"""Tests for API endpoints."""
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from app.main import create_app

app = create_app()
client = TestClient(app)


class TestHealthEndpoint:
    def test_health(self):
        r = client.get("/api/v1/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"


class TestAuthEndpoint:
    def test_login_success(self):
        r = client.post("/api/v1/auth/token", data={"username": "admin", "password": "admin"})
        assert r.status_code == 200
        assert "access_token" in r.json()

    def test_login_failure(self):
        r = client.post("/api/v1/auth/token", data={"username": "admin", "password": "wrong"})
        assert r.status_code == 401


class TestProtectEndpoint:
    def test_protect_no_auth(self):
        r = client.post("/api/v1/protect")
        assert r.status_code == 401
