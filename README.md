# Wallet API

A small FastAPI wallet backed by SQLite. All balances and request amounts are integer paise.

## Run

`uv run` syncs the project dependencies and starts the server in one command:

```bash
uv run uvicorn main:app --reload --port "${WALLET_PORT:-8080}"
```

The server uses port 8080 by default. Set `WALLET_PORT` before launching to choose another port, for example `export WALLET_PORT=9000` and then run the same command. Swagger UI is available at <http://127.0.0.1:8080/docs>. The database is `wallet.db` in the current directory; set `WALLET_DB_PATH` to choose another file.

Run tests with `uv run pytest`.

## Example requests

```bash
curl -X POST http://127.0.0.1:8080/accounts
curl -X POST http://127.0.0.1:8080/accounts/1/deposit \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: deposit-001' \
  -d '{"amount_paise": 25000}'
curl -X POST http://127.0.0.1:8080/transfers \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: transfer-001' \
  -d '{"from_account_id": 1, "to_account_id": 2, "amount_paise": 5000}'
curl http://127.0.0.1:8080/accounts/1
```

Amounts must be positive integers. Reuse an idempotency key only for a retry of the same operation and payload.
