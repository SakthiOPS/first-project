# Architecture (Stage 1)

```
React (Vite) --/api--> Django + DRF --> MySQL
   |                       |
   |                       +-- apps.core      StoreSettings (singleton), AuditLog, pagination
   |                       +-- apps.accounts  User(role), permissions, JWT login per role, employees
   |                       +-- apps.catalog   Category, Subcategory, Brand, Supplier, Product, StockMovement, CSV importer
   +-- apps.customers Customer, CreditPayment
   +-- apps.sales     Offer, Invoice(+Items snapshot, Payments), SalesReturn; billing_core (pure maths), services, pdf, escpos
   +-- apps.inspection StockCheck(+Lines), InspectionNote
   +-- apps.reports   dashboard + report endpoints
   +-- AuthContext, ProtectedRoute (UX only), role dashboards
```

## Security decisions
* Passwords: Django PBKDF2 hashing; never returned by any API; initial accounts get `must_change_password`.
* Authorization: DRF permission classes (`apps/accounts/permissions.py`) on every view. A global default blocks
  accounts that still must change their password. Frontend route guards are only a convenience.
* Separate login endpoints per role: a correct password on the wrong role's page returns 403.
* JWT access (30 min) + rotating refresh (12 h) with blacklist; logout and password change revoke refresh tokens.
* Login throttling (10/min per IP, uses Django's cache - use Redis/Memcached when running several workers).
* Audit log for logins, failures, password changes, employee/catalogue changes, stock adjustments.
* Cashiers/Inspectors never receive `purchase_price` or supplier data.
* Tokens are kept in `localStorage` (survives reloads during a shift). Trade-off: XSS exposure; mitigate by keeping dependencies minimal.

## Data rules
* Nothing referenced by history is ever hard-deleted: `DELETE` on products/categories/brands archives them.
  Foreign keys use `PROTECT`.
* `Product.current_stock` changes only through `apply_stock_movement()` (row lock + ledger row in one transaction).
* Money/quantities use `DecimalField`; check constraints keep prices non-negative (enforced by MySQL 8.0.16+).
* Optional unique fields (`barcode`, `shortcut_key`) use NULL, not empty strings, because MySQL cannot enforce conditional unique indexes.
* Invoice item snapshots (so old invoices never change) arrive with the invoice models in Stage 3/4.

## Deferred
Background tasks (e.g. Celery) are not added yet; they will be introduced in Stage 4/5 for PDF jobs if needed.

## Stages 3-6 design notes
* `sales/billing_core.py` is pure Decimal arithmetic (unit-tested without a database). `sales/services.py` wraps it in ONE database
  transaction per invoice: row locks on products (ordered by id) and customer, stock ledger writes, invoice number from a locked
  per-day counter, idempotency via the POS-generated `client_uuid` (unique) so a double-click or retry cannot create two bills.
* The POS never computes money itself: every cart change calls `/sales/preview/`; only "change due" is a display convenience.
* Invoice items store snapshots (name, code, brand, price, cost, GST, discount) so price changes never alter old invoices.
* Reports group by a stored `business_date` (no MySQL time-zone tables needed).
* Background tasks (Celery) were NOT added: PDF/print run inside the request. Add a queue if volumes grow.
