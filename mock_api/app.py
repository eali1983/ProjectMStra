from decimal import Decimal, InvalidOperation
from pathlib import Path
import uuid
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel

app = FastAPI(title="CoreBank Mock API")
STATIC_DIR = Path(__file__).parent / "static"


@app.get("/")
def serve_ui():
    return FileResponse(STATIC_DIR / "index.html")


class LoginRequest(BaseModel):
    username: str
    password: str


class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: str
    currency: str = "USD"


ACCOUNTS: dict[str, dict[str, str]] = {
    "CHK-1001": {"account_id": "CHK-1001", "owner": "alice_doe", "balance": "1500.00"},
    "SAV-2001": {"account_id": "SAV-2001", "owner": "alice_doe", "balance": "500.00"},
    "CHK-9999": {"account_id": "CHK-9999", "owner": "bob_smith", "balance": "5000.00"},
}

IDEMPOTENCY_STORE: dict[str, dict] = {}


@app.post("/auth/login")
def login(payload: LoginRequest):
    if not payload.username or not payload.password:
        raise HTTPException(status_code=401, detail={"error_code": "INVALID_CREDENTIALS"})
    return {"access_token": f"mock-token-{payload.username}", "token_type": "bearer"}


@app.get("/accounts/{account_id}")
def get_account(account_id: str, authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error_code": "UNAUTHORIZED"})
    account = ACCOUNTS.get(account_id)
    if not account:
        raise HTTPException(status_code=404, detail={"error_code": "ACCOUNT_NOT_FOUND"})
    return account


@app.post("/transfers", status_code=201)
async def create_transfer(
    payload: TransferRequest,
    request: Request,
    authorization: str | None = Header(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error_code": "UNAUTHORIZED"})

    requester = authorization.replace("Bearer ", "").replace("mock-token-", "", 1)

    if idempotency_key and idempotency_key in IDEMPOTENCY_STORE:
        return IDEMPOTENCY_STORE[idempotency_key]

    try:
        amount = Decimal(payload.amount).quantize(Decimal("0.01"))
    except InvalidOperation:
        raise HTTPException(status_code=422, detail={"error_code": "INVALID_AMOUNT"})

    if amount <= Decimal("0.00"):
        raise HTTPException(status_code=422, detail={"error_code": "INVALID_AMOUNT"})

    if payload.from_account == payload.to_account:
        raise HTTPException(
            status_code=400,
            detail={
                "error_code": "SAME_ACCOUNT_TRANSFER",
                "message": "Source and destination accounts must differ",
            },
        )

    source = ACCOUNTS.get(payload.from_account)
    dest = ACCOUNTS.get(payload.to_account)
    if not source or not dest:
        raise HTTPException(status_code=404, detail={"error_code": "ACCOUNT_NOT_FOUND"})

    if source["owner"] != requester:
        raise HTTPException(
            status_code=403,
            detail={"error_code": "UNAUTHORIZED_ACCOUNT_ACCESS"},
        )

    source_bal = Decimal(source["balance"])
    dest_bal = Decimal(dest["balance"])

    if source_bal < amount:
        raise HTTPException(
            status_code=422,
            detail={"error_code": "INSUFFICIENT_FUNDS"},
        )

    source["balance"] = f"{source_bal - amount:.2f}"
    dest["balance"] = f"{dest_bal + amount:.2f}"

    result = {
        "transfer_id": f"txn-{uuid.uuid4().hex[:8]}",
        "status": "COMPLETED",
        "from_account": payload.from_account,
        "to_account": payload.to_account,
        "amount": f"{amount:.2f}",
        "currency": payload.currency,
        "url": str(request.url),
    }

    if idempotency_key:
        IDEMPOTENCY_STORE[idempotency_key] = result

    return result