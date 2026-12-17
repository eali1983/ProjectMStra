import os
import pytest
import requests

BASE_API_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
BASE_UI_URL = os.getenv("UI_BASE_URL", "http://127.0.0.1:8000")


@pytest.fixture(scope="session")
def auth_token() -> str:
    resp = requests.post(
        f"{BASE_API_URL}/auth/login",
        json={"username": "alice_doe", "password": "TestPassword123!"},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


@pytest.fixture
def api_session(auth_token: str) -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "Authorization": f"Bearer {auth_token}",
            "Content-Type": "application/json",
        }
    )
    return session


@pytest.fixture
def ui_base_url() -> str:
    return BASE_UI_URL