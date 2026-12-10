# bsm-api — guidance for working in this repo

## What this is
Backend for the Bar Stock Management System, Phase 1: a web app replacing a DOS-era FoxPro stock/cash
system for **three licensed liquor outlets** under one ownership. AWS, serverless-first. CDK (Python) for
infra, FastAPI (Python) for the application, deployed as a single Lambda behind API Gateway. DynamoDB for
data — multiple tables, not single-table design.

**Working inside `app/`?** Read [`app/CLAUDE.md`](app/CLAUDE.md) first — it governs the FastAPI
application's code organization (the router → service → repository layering, where types/schemas and
utils live, import conventions). This file covers business rules; that one covers where code goes.

**The authoritative requirements document is
[`docs/Bar-Stock-Management-System-Requirements.pdf`](docs/Bar-Stock-Management-System-Requirements.pdf)**
(13 sections, signed-off for Phase 1). Section numbers below (`§x.y`) refer to it. When a requirement is
unclear or seems to conflict with this file, re-read the PDF section cited — this file is a working
summary, the PDF is the source of truth, *except* for the one resolved contradiction noted below.

## Known resolved contradiction in the PDF
§3.4 says item/supplier management is admin-only for create **and** edit. §4.5 says any user may create a
new item or supplier. **These conflict. Resolved: §4.5 wins** — any authenticated user (admin, employee,
or data entry) can create a new item or supplier; only *editing* an existing one (price changes, renaming,
deactivating) is admin-only. The PDF's §3.4 wording still needs a correction pass before final client
sign-off — that's tracked outside this repo, not something to "fix" in code.

## Roles (§3) — three, not two
- **Administrator** — all outlets, full create+correct, sole manager of catalogue/outlets/users.
- **Employee** — one assigned outlet. Can create (§3.2) but never correct a saved record unless holding an
  active access grant (§9) for that record type.
- **Data entry** — all three outlets, can create records for any of them, but **can never correct a saved
  record and can never hold an access grant**. Exists for the one person who centrally enters each outlet's
  end-of-day figures.

## The core permission rule (§3.2, §3.3) — applies to every module
- **Create**: a new record for a date with no saved record yet. Employee: own outlet, today or any earlier
  unfilled date. Data entry: any outlet, same date rule. Administrator: any outlet, any date. **Future
  dates are never allowed, for anyone.**
- **Correct**: an already-saved record. **Administrator only, or an employee holding an active access
  grant covering that record type at their outlet** (§9). Data entry can never correct, full stop. Every
  correction requires a reason, written to the audit trail (§10.1).
- **Permanently restricted** (§3.4, as resolved above): outlet and user management are admin-only for both
  create and edit, always — access grants can never unlock these. Item/supplier *creation* is open to any
  user (§4.5); item/supplier *editing* is admin-only.
- **Backfilling a missing day recalculates forward automatically** (§3.2) — daily stock, empties, and day
  book balances are chained (each day's opening/brought-forward comes from the previous saved day). Saving
  an earlier day that was missing must walk forward and recompute every later day's stored balance, not
  just leave them stale. This is the single trickiest piece of business logic in the system — build and
  test it deliberately, don't bolt it on later.

## Calculation integrity (§12.6) — non-negotiable
**All chained-balance calculations and all permission checks must run server-side and must not be
bypassable from the browser.** The frontend never computes or submits a derived value (closing stock, a
running balance, a day's total) — it submits raw entered figures only (sales quantity, purchased/returned
counts, a line amount's inputs), and this API computes and stores the derived ones. Never accept a
client-supplied "closing stock" or "balance" field as authoritative.

## Data model (see `docs/architecture notes` in the planning repo for the full table design)
One DynamoDB table per aggregate root: `Outlets`, `Users`, `Companies`, `Items`, `ItemOutletSettings`,
`PriceHistory`, `Purchases`, `DailyStock`, `EmptiesLedger`, `DayBookEntries`, `DayBookFieldCatalog`,
`AccessRequests`, `AuditLog`. Three modules (`DailyStock`, `EmptiesLedger`, `DayBookEntries`) use a
sortable date as the sort key specifically so "most recent record before date X" is one `Query` with
`ScanIndexForward=False, Limit=1` — this is what makes the chained-balance logic above tractable.

## Module-specific rules worth remembering
- **Items** (§4): shared catalogue across all outlets. `shortCode` is system-generated at creation (3
  letters from the name + the size letter, numeric suffix on collision), never typed, and never
  regenerated if the name changes later. Size is one of Quart/Nip/Pint — confirmed complete set.
- **Purchases** (§5): always exactly one outlet. The line rate is never typed — it's a snapshot of the
  outlet's effective cost price at save time. Correcting a purchase may change the company, the reference
  field, and the item lines (add/remove included).
- **Empties** (§7): tracked **per outlet, per supplier company — not per item**, in whole units, with
  crates and bottles as two **entirely separate** running balances (no conversion between them). Entered
  independently of Purchases — recording a purchase never creates or populates an empties entry.
  `balance(n) = balance(n-1) + purchased(n) - returned(n)`; a return can exceed the balance, going
  negative (a credit, carried forward). Only `purchased`/`returned` are tracked in Phase 1 — no
  `issued`/`damaged`/`sold`, no monetary valuation.
- **Day book** (§8): two sections (Money In / Money Out). Only brought-forward and sales are computed;
  everything else — including any empties-related cash figure — is typed by the user, with no automatic
  link to the empties ledger. The field catalogue (89 codes: 10 income + 79 expense) is config data, not
  hardcoded — seed it once, keep it editable later without a redeploy. A label can appear only once per
  day's entry.
- **Access requests** (§9): resource-type-wide grants (not record-specific), covering `stock`, `empties`,
  `dayBook`, or `purchase` only. Duration is a fixed list — 5 hours (default), 24 hours, 1 week — never
  arbitrary. Two approval routes, both always available: in-app admin inbox, and an email with
  approve/deny links plus a single-use numeric code (expires in 30 minutes, rate-limited). A correction
  made under a grant is visibly tagged in the audit trail.
- **Reporting** (§10.2): admin-only, per outlet + per month. Report layout must match a client-supplied
  sample — **that sample hasn't arrived yet**; don't finalize exact report output formatting until it does.

## Out of scope for Phase 1 (§11) — don't build these
Barcode/POS, product categories beyond size, purchase-on-credit tracking, empties valuation or
issued/damaged/sold tracking, offline entry, historical data migration, permanent parallel running with
the old system (a short pilot overlap is planned, not permanent), compliance/retention enforcement.

## Tech conventions
- `infra/` and `app/` are separate Python environments — `infra`'s CDK deps never get bundled into the
  Lambda; `app`'s runtime deps never pollute the CDK synth environment.
- Lambda packaging is split: runtime dependencies go in a `PythonLayerVersion` built from `app/layer/`
  (a folder containing **only** `requirements.txt` — add runtime deps there, not to `app/requirements.txt`,
  which just includes it), and the function code is the plain `app/` source via `Code.from_asset`. This
  way Docker/pip only run when dependencies change, never on a code-only deploy. Don't hand-roll zip
  packaging, and don't put anything else in `app/layer/` (it would change the layer's hash).
- One Lambda for the whole API (a "Lambdalith" via Mangum), not one Lambda per route.
- API Gateway **HTTP API**, not REST API — cheaper, and its built-in JWT authorizer validates Cognito
  tokens without a custom Lambda authorizer.
- Authorization lives in **one** reusable dependency (e.g. `require(resource_type, action)`), not scattered
  per-route checks — this is how §12.6's "unbypassable" requirement is actually satisfied.
- Repository-per-table pattern using boto3's **resource** API, not the low-level client.
- Tests use `pytest` + `moto` (mocked AWS) — no hitting real AWS from the test suite.
