import uuid
import pytest


@pytest.mark.api
@pytest.mark.smoke
@pytest.mark.idempotency
def test_duplicate_transfer_with_same_idempotency_key_does_not_double_debit(api_session):
    base_url = "http://localhost:8000"
    idempotency_key = f"idem-{uuid.uuid4()}"

    # Seed or fetch current balances before test
    before_from = api_session.get(f"{base_url}/accounts/CHK-1001", timeout=10).json()["balance"]
    before_to = api_session.get(f"{base_url}/accounts/SAV-2001", timeout=10).json()["balance"]

    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "100.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": idempotency_key}

    first_resp = api_session.post(f"{base_url}/transfers", json=payload, headers=headers, timeout=10)
    assert first_resp.status_code in (200, 201)
    first_data = first_resp.json()

    # Retry identical request with the same Idempotency-Key
    retry_resp = api_session.post(f"{base_url}/transfers", json=payload, headers=headers, timeout=10)
    assert retry_resp.status_code in (200, 201)
    assert retry_resp.json()["transfer_id"] == first_data["transfer_id"]

    after_from = api_session.get(f"{base_url}/accounts/CHK-1001", timeout=10).json()["balance"]
    after_to = api_session.get(f"{base_url}/accounts/SAV-2001", timeout=10).json()["balance"]

    assert float(after_from) == pytest.approx(float(before_from) - 100.00)
    assert float(after_to) == pytest.approx(float(before_to) + 100.00)


@pytest.mark.api
def test_transfer_exceeding_balance_is_rejected(api_session):
    base_url = "http://localhost:8000"
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "999999.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{base_url}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 422)

@pytest.mark.api
def test_transfer_exceeding_balance_is_rejected(api_session):
    base_url = "http://localhost:8000"
    payload = {
        "from_account": "CHK-1001",
        "to_account": "SAV-2001",
        "amount": "999999.00",
        "currency": "USD",
    }
    headers = {"Idempotency-Key": f"idem-{uuid.uuid4()}"}

    resp = api_session.post(f"{base_url}/transfers", json=payload, headers=headers, timeout=10)
    assert resp.status_code in (400, 422)
    body = resp.json()
    error_code = body.get("error_code") or body.get("detail", {}).get("error_code")
    assert error_code == "INSUFFICIENT_FUNDS"