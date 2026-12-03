"""Transfer endpoint and transfer-specific balance rules."""

from fastapi import APIRouter, Header, HTTPException, Request

from wallet_api.database import replay, require_account, save_replay, transaction
from wallet_api.schemas import AccountResponse, TransferRequest, TransferResponse

router = APIRouter()


@router.post("/transfers", response_model=TransferResponse, summary="Transfer paise between accounts")
def transfer(
    body: TransferRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> TransferResponse:
    payload = {"operation": "transfer", **body.model_dump()}
    with transaction(request.app.state.database_path) as db:
        original = replay(db, idempotency_key, payload)
        if original is not None:
            return TransferResponse(**original)
        if body.from_account_id == body.to_account_id:
            raise HTTPException(status_code=400, detail="Self-transfers are not allowed")
        source = require_account(db, body.from_account_id)
        destination = require_account(db, body.to_account_id)
        if source["balance_paise"] < body.amount_paise:
            raise HTTPException(status_code=400, detail="Insufficient funds")
        source_balance = source["balance_paise"] - body.amount_paise
        destination_balance = destination["balance_paise"] + body.amount_paise
        db.execute(
            "UPDATE accounts SET balance_paise=? WHERE id=?",
            (source_balance, body.from_account_id),
        )
        db.execute(
            "UPDATE accounts SET balance_paise=? WHERE id=?",
            (destination_balance, body.to_account_id),
        )
        response = TransferResponse(
            from_account=AccountResponse(
                account_id=body.from_account_id, balance_paise=source_balance
            ),
            to_account=AccountResponse(
                account_id=body.to_account_id, balance_paise=destination_balance
            ),
        )
        save_replay(db, idempotency_key, payload, response.model_dump())
        return response
