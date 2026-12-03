"""FastAPI application entry point."""

import os
from os import PathLike

from fastapi import FastAPI

from wallet_api.accounts import router as accounts_router
from wallet_api.database import initialize_database
from wallet_api.transfers import router as transfers_router


def create_app(database_path: str | PathLike[str] = "wallet.db") -> FastAPI:
    path = str(database_path)
    initialize_database(path)

    app = FastAPI(title="Wallet API", version="1.0.0")
    app.state.database_path = path
    app.include_router(accounts_router)
    app.include_router(transfers_router)
    return app


app = create_app(os.environ.get("WALLET_DB_PATH", "wallet.db"))
