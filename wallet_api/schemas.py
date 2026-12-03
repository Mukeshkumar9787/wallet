"""Pydantic request and response models."""

from pydantic import BaseModel, Field, StrictInt


class AccountResponse(BaseModel):
    account_id: int = Field(description="Unique account identifier")
    balance_paise: int = Field(description="Current balance in paise")


class DepositRequest(BaseModel):
    amount_paise: StrictInt = Field(gt=0, description="Positive amount in paise")


class TransferRequest(BaseModel):
    from_account_id: StrictInt = Field(gt=0, description="Source account")
    to_account_id: StrictInt = Field(gt=0, description="Destination account")
    amount_paise: StrictInt = Field(gt=0, description="Positive amount in paise")


class TransferResponse(BaseModel):
    from_account: AccountResponse
    to_account: AccountResponse
