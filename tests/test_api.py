from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as test_client:
        yield test_client


def new_account(client):
    response = client.post("/accounts")
    assert response.status_code == 201
    return response.json()["account_id"]


def test_transfer_success_and_insufficient_funds(client):
    source, destination = new_account(client), new_account(client)
    assert client.post(f"/accounts/{source}/deposit", json={"amount_paise": 1000}).status_code == 200

    response = client.post("/transfers", json={
        "from_account_id": source, "to_account_id": destination, "amount_paise": 350,
    })
    assert response.status_code == 200
    assert client.get(f"/accounts/{source}").json()["balance_paise"] == 650
    assert client.get(f"/accounts/{destination}").json()["balance_paise"] == 350

    refused = client.post("/transfers", json={
        "from_account_id": source, "to_account_id": destination, "amount_paise": 1000,
    })
    assert refused.status_code == 400
    assert client.get(f"/accounts/{source}").json()["balance_paise"] == 650
    assert client.get(f"/accounts/{destination}").json()["balance_paise"] == 350


def test_idempotency_retries_and_payload_conflict(client):
    source, destination = new_account(client), new_account(client)
    client.post(f"/accounts/{source}/deposit", json={"amount_paise": 500})
    headers = {"Idempotency-Key": "transfer-1"}
    payload = {"from_account_id": source, "to_account_id": destination, "amount_paise": 125}
    first = client.post("/transfers", json=payload, headers=headers)
    second = client.post("/transfers", json=payload, headers=headers)
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert client.get(f"/accounts/{source}").json()["balance_paise"] == 375
    assert client.post("/transfers", json={**payload, "amount_paise": 126}, headers=headers).status_code == 409

    headers = {"Idempotency-Key": "deposit-1"}
    first = client.post(f"/accounts/{source}/deposit", json={"amount_paise": 25}, headers=headers)
    second = client.post(f"/accounts/{source}/deposit", json={"amount_paise": 25}, headers=headers)
    assert first.json() == second.json()
    assert client.get(f"/accounts/{source}").json()["balance_paise"] == 400


def test_validation_and_missing_accounts(client):
    account_id = new_account(client)
    for amount in (0, -1, 1.5, True):
        assert client.post(f"/accounts/{account_id}/deposit", json={"amount_paise": amount}).status_code == 422
    assert client.get("/accounts/9999").status_code == 404
    assert client.post(f"/accounts/9999/deposit", json={"amount_paise": 1}).status_code == 404
    assert client.post("/transfers", json={
        "from_account_id": account_id, "to_account_id": account_id, "amount_paise": 1,
    }).status_code == 400


def test_concurrent_transfers_conserve_money(client):
    source, destination = new_account(client), new_account(client)
    client.post(f"/accounts/{source}/deposit", json={"amount_paise": 1000})

    def move(_):
        return client.post("/transfers", json={
            "from_account_id": source, "to_account_id": destination, "amount_paise": 1,
        })

    with ThreadPoolExecutor(max_workers=12) as pool:
        responses = list(pool.map(move, range(80)))
    balances = [client.get(f"/accounts/{account_id}").json()["balance_paise"] for account_id in (source, destination)]
    assert sum(balances) == 1000
    assert all(balance >= 0 for balance in balances)
    assert sum(response.status_code == 200 for response in responses) == 80


def test_balance_persists_after_reopening_database(tmp_path):
    path = tmp_path / "persistent.db"
    with TestClient(create_app(path)) as client:
        account_id = new_account(client)
        client.post(f"/accounts/{account_id}/deposit", json={"amount_paise": 9876})
    with TestClient(create_app(path)) as client:
        assert client.get(f"/accounts/{account_id}").json()["balance_paise"] == 9876
