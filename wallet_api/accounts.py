"""Account creation, deposit, and balance endpoints."""

from contextlib import closing

from fastapi import APIRouter, Header, Request

from wallet_api.database import connect, replay, require_account, save_replay, transaction
from wallet_api.schemas import AccountResponse, DepositRequest

router = APIRouter()


@router.post("/accounts", response_model=AccountResponse, status_code=201, summary="Create an account")
def create_account(request: Request) -> AccountResponse:
    with transaction(request.app.state.database_path) as db:
        cursor = db.execute("INSERT INTO accounts DEFAULT VALUES")
        return AccountResponse(account_id=cursor.lastrowid, balance_paise=0)


@router.post("/accounts/{account_id}/deposit", response_model=AccountResponse, summary="Deposit paise")
def deposit(
    account_id: int,
    body: DepositRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> AccountResponse:
    payload = {"operation": "deposit", "account_id": account_id, "amount_paise": body.amount_paise}
    with transaction(request.app.state.database_path) as db:
        original = replay(db, idempotency_key, payload)
        if original is not None:
            return AccountResponse(**original)
        row = require_account(db, account_id)
        balance = row["balance_paise"] + body.amount_paise
        db.execute("UPDATE accounts SET balance_paise=? WHERE id=?", (balance, account_id))
        response = AccountResponse(account_id=account_id, balance_paise=balance)
        save_replay(db, idempotency_key, payload, response.model_dump())
        return response


@router.get("/accounts/{account_id}", response_model=AccountResponse, summary="Read an account balance")
def get_account(account_id: int, request: Request) -> AccountResponse:
    with closing(connect(request.app.state.database_path)) as db:
        row = require_account(db, account_id)
        return AccountResponse(account_id=row["id"], balance_paise=row["balance_paise"])
