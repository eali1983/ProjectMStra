from collections.abc import Callable
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from mock_api.db import BankDatabase

app = FastAPI(title="CoreBank Mock API")
STATIC_DIR = Path(__file__).parent / "static"
db = BankDatabase()

_shutdown_callback: Callable[[], None] | None = None


def set_shutdown_callback(callback: Callable[[], None] | None) -> None:
    global _shutdown_callback
    _shutdown_callback = callback


@app.get("/")
def serve_ui():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/system/exit")
def exit_application():
    if _shutdown_callback is not None:
        _shutdown_callback()
    return {"status": "shutting_down"}


class LoginRequest(BaseModel):
    username: str
    password: str


class TransferRequest(BaseModel):
    from_account: str
    to_account: str
    amount: str
    currency: str = "USD"


@app.post("/auth/login")
def login(payload: LoginRequest):
    if not payload.username or not payload.password:
        raise HTTPException(status_code=401, detail={"error_code": "INVALID_CREDENTIALS"})
    return {"access_token": f"mock-token-{payload.username}", "token_type": "bearer"}


@app.get("/accounts/{account_id}")
def get_account(account_id: str, authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error_code": "UNAUTHORIZED"})
    account = db.get_account(account_id)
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

    if idempotency_key:
        cached = db.get_idempotent_response(idempotency_key)
        if cached:
            status_code, body = cached
            return JSONResponse(status_code=status_code, content=body)

    status_code, body = db.execute_transfer(
        requester=requester,
        from_account=payload.from_account,
        to_account=payload.to_account,
        amount_raw=payload.amount,
        currency=payload.currency,
        url=str(request.url),
    )

    if idempotency_key and status_code in (200, 201):
        db.save_idempotent_response(idempotency_key, status_code, body)

    return JSONResponse(status_code=status_code, content=body)