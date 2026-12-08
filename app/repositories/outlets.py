"""Repository for the Outlets table. One class per table (PDF-driven multi-table design); boto3's
resource API, not the low-level client, to keep item (de)serialization out of every call site.
"""

import os

import boto3


class OutletsRepository:
    def __init__(self) -> None:
        table_name = os.environ["TABLE_OUTLETS"]
        self._table = boto3.resource("dynamodb").Table(table_name)

    def list_all(self) -> list[dict]:
        response = self._table.scan()
        return response.get("Items", [])
        # NOTE: `scan` is fine here — three outlets total (PDF §13), never worth a Query/GSI for this.

    def create(self, *, outlet_id: str, name: str) -> dict:
        item = {"outletId": outlet_id, "name": name, "active": True}
        self._table.put_item(Item=item)
        return item
