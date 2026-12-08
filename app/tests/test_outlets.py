"""Proves the Phase 1 skeleton end to end at the application layer: a request with no verified
identity is rejected, and one with LOCAL_AUTH_BYPASS enabled can create and list an outlet against a
moto-mocked DynamoDB table — no real AWS involved.
"""

import os

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

TABLE_NAME = "bsm-test-outlets"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("TABLE_OUTLETS", TABLE_NAME)
    monkeypatch.setenv("LOCAL_AUTH_BYPASS", "1")

    with mock_aws():
        boto3.resource("dynamodb").create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "outletId", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "outletId", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        from main import app  # imported inside the mock so repositories see the mocked AWS session

        yield TestClient(app)


def test_rejects_request_with_no_identity(client, monkeypatch):
    monkeypatch.delenv("LOCAL_AUTH_BYPASS", raising=False)
    response = client.get("/outlets")
    assert response.status_code == 401


def test_create_and_list_outlet(client):
    created = client.post("/outlets", json={"name": "Kandy Road"})
    assert created.status_code == 201
    assert created.json()["name"] == "Kandy Road"

    listed = client.get("/outlets")
    assert listed.status_code == 200
    assert [o["name"] for o in listed.json()] == ["Kandy Road"]
