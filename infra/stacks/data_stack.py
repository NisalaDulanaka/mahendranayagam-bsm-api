"""DynamoDB tables for the Bar Stock Management System.

One table per aggregate root (not single-table design), per the agreed approach. See
docs/architecture/Project-Setup-Plan.md in the planning repo for the full design rationale, and
Bar-Stock-Management-System-Requirements.pdf for the business rules each table backs.

Phase 1 scaffold: tables and their primary/secondary keys are defined; GSIs are limited to the ones
already known to be needed (search, admin inboxes). More will be added as modules are built out —
adding a GSI later is a non-breaking, low-risk change, so under-building here is the safer default.
"""

from aws_cdk import RemovalPolicy, Stack
from aws_cdk import aws_dynamodb as dynamodb
from constructs import Construct

from environments import Environment


class DataStack(Stack):
    def __init__(
        self, scope: Construct, construct_id: str, *, deploy_env: Environment, **kwargs
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        removal_policy = RemovalPolicy.RETAIN if deploy_env.retain_data else RemovalPolicy.DESTROY

        def table(name: str, partition_key: str, sort_key: str | None = None) -> dynamodb.Table:
            return dynamodb.Table(
                self,
                name,
                table_name=deploy_env.resource_name(name.lower()),
                partition_key=dynamodb.Attribute(name=partition_key, type=dynamodb.AttributeType.STRING),
                sort_key=(
                    dynamodb.Attribute(name=sort_key, type=dynamodb.AttributeType.STRING)
                    if sort_key
                    else None
                ),
                billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
                point_in_time_recovery=True,  # PDF §12.3 — automated backups
                removal_policy=removal_policy,
            )

        outlets = table("Outlets", "outletId")

        users = table("Users", "userId")
        users.add_global_secondary_index(
            index_name="byOutlet",
            partition_key=dynamodb.Attribute(name="outletId", type=dynamodb.AttributeType.STRING),
        )

        companies = table("Companies", "companyId")
        companies.add_global_secondary_index(
            index_name="byNamePrefix",
            partition_key=dynamodb.Attribute(name="namePrefix", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="name", type=dynamodb.AttributeType.STRING),
        )

        items = table("Items", "itemId")
        items.add_global_secondary_index(
            # Searchable-by-code-or-name item picker (PDF §4.5). A real prefix/substring search is a
            # later refinement (see Project-Setup-Plan.md's note on skipping OpenSearch) — this GSI
            # supports "starts with" lookups cheaply in the meantime.
            index_name="byNamePrefix",
            partition_key=dynamodb.Attribute(name="namePrefix", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="name", type=dynamodb.AttributeType.STRING),
        )
        items.add_global_secondary_index(
            index_name="byShortCode",
            partition_key=dynamodb.Attribute(name="shortCode", type=dynamodb.AttributeType.STRING),
        )

        item_outlet_settings = table("ItemOutletSettings", "outletId", "itemId")
        item_outlet_settings.add_global_secondary_index(
            index_name="byItem",
            partition_key=dynamodb.Attribute(name="itemId", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="outletId", type=dynamodb.AttributeType.STRING),
        )

        # pk = f"{itemId}#{outletId}", sk = changedAt (ISO timestamp, sortable newest-last)
        price_history = table("PriceHistory", "pk", "changedAt")

        purchases = table("Purchases", "outletId", "purchaseId")
        purchases.add_global_secondary_index(
            index_name="byCompany",
            partition_key=dynamodb.Attribute(name="companyId", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="date", type=dynamodb.AttributeType.STRING),
        )

        # pk = f"{outletId}#{itemId}", sk = date (YYYY-MM-DD) — "most recent before date X" is a Query
        # with ScanIndexForward=False, Limit=1. See CLAUDE.md's calculation-integrity note.
        daily_stock = table("DailyStock", "pk", "date")

        # pk = f"{outletId}#{companyId}", sk = date. Independent running balances for crates and
        # bottles are fields on the same item, not separate tables (PDF §7.1).
        empties_ledger = table("EmptiesLedger", "pk", "date")

        day_book_entries = table("DayBookEntries", "outletId", "date")

        day_book_field_catalog = table("DayBookFieldCatalog", "fieldId")

        access_requests = table("AccessRequests", "requestId")
        access_requests.add_global_secondary_index(
            index_name="byOutletStatus",
            partition_key=dynamodb.Attribute(name="outletId", type=dynamodb.AttributeType.STRING),
            sort_key=dynamodb.Attribute(name="status", type=dynamodb.AttributeType.STRING),
        )
        access_requests.add_global_secondary_index(
            index_name="byRequestedBy",
            partition_key=dynamodb.Attribute(name="requestedBy", type=dynamodb.AttributeType.STRING),
        )

        # pk = outletId, or "ALL" for actions not scoped to one outlet (item/company/user management).
        audit_log = table("AuditLog", "pk", "auditId")

        self.tables: dict[str, dynamodb.Table] = {
            "outlets": outlets,
            "users": users,
            "companies": companies,
            "items": items,
            "item_outlet_settings": item_outlet_settings,
            "price_history": price_history,
            "purchases": purchases,
            "daily_stock": daily_stock,
            "empties_ledger": empties_ledger,
            "day_book_entries": day_book_entries,
            "day_book_field_catalog": day_book_field_catalog,
            "access_requests": access_requests,
            "audit_log": audit_log,
        }
