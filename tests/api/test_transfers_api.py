import uuid
import pytest
import requests

BASE_URL = "http://127.0.0.1:8000"


@pytest.mark.api
@pytest.mark.smoke
@pytest.mark.idempotency
def test_duplicate_transfer_with_same_idempotency_key_does_not_double_debit(api_session):
    idempotency_key = f"idem-{uuid.uuid4()}"

    before_from = api_session.get(f"{BASE_URL}/accounts/CHK-1001", timeout=10).json()["balance"]
    before_to = api_session.get(f"{BASE_URL}/accounts/SAV-2001", timeout=10).json()["balance"]

    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "100.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": idempotency_key}

    first_resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert first_resp.status_code in (200, 201)
    first_data = first_resp.json()

    retry_resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert retry_resp.status_code in (200, 201)
    assert retry_resp.json()["transfer_id"] == first_data["transfer_id"]

    after_from = api_session.get(f"{BASE_URL}/accounts/CHK-1001", timeout=10).json()["balance"]
    after_to = api_session.get(f"{BASE_URL}/accounts/SAV-2001", timeout=10).json()["balance"]

    assert float(after_from) == pytest.approx(float(before_from) - 100.00)
    assert float(after_to) == pytest.approx(float(before_to) + 100.00)


@pytest.mark.api
def test_transfer_exceeding_balance_is_rejected(api_session):
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "999999.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 422)
    body = resp.json()
    error_code = body.get("error_code") or body.get("detail", {}).get("error_code")
    assert error_code == "INSUFFICIENT_FUNDS"


@pytest.mark.api
@pytest.mark.security
def test_transfer_without_auth_header_is_rejected():
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "10.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = requests.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (401, 403)


@pytest.mark.api
@pytest.mark.security
def test_transfer_with_invalid_token_is_rejected():
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "10.00",
        "currency": "USD",
    }
    headers = {
        "Authorization": "Bearer invalid-token-123",
        "Idempotency-Key": f"idem-{uuid.uuid4()}",
    }

    resp = requests.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (401, 403)


@pytest.mark.api
@pytest.mark.security
def test_transfer_from_another_users_account_is_forbidden(api_session):
    payload = {
        "from_account": "CHK-9999",
        "to_account": "SAV-2001",
        "amount": "10.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code == 403


@pytest.mark.api
@pytest.mark.parametrize("bad_amount", ["0.00", "-25.00", "abc"])
def test_transfer_with_invalid_amount_is_rejected(api_session, bad_amount):
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": bad_amount,
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 422)


@pytest.mark.api
def test_transfer_to_same_account_is_rejected(api_session):
    payload = {
        "from_account": "CHK-1001",
        "to_account": "CHK-1001",
        "amount": "10.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 422)


@pytest.mark.api
def test_transfer_with_nonexistent_account_is_rejected(api_session):
    payload = {
        "from_account": "CHK-0000",
        "to_account": "SAV-2001",
        "amount": "10.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{BASE_URL}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 404, 422)