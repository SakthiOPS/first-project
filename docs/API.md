# API reference

Base URL `/api`, JSON. Send `Authorization: Bearer <access>`. Lists are paginated (`?limit=50&page=2`, max 200),
support `?search=` and `?ordering=`. Errors: `{"detail": "...", "field": "..."}` (billing) or DRF field errors.

## Auth
`POST /auth/login/{admin|inspector|cashier}/` (401 bad credentials, 403 wrong role page, 429 throttled) - `POST /auth/refresh/` -
`POST /auth/logout/` - `GET /auth/me/` - `POST /auth/change-password/` - `GET|POST|DELETE /auth/profile/` (own profile photo, multipart `avatar`, max 2 MB).

## Accounts / core
Admin: `/accounts/employees/` (+ `deactivate/`, `activate/`, `reset-password/`; no delete).
`GET /health/` - `GET|PATCH /core/settings/` (read: any role, write: Admin; multipart for the banner image) -
`GET /core/audit-logs/` (Admin all; Inspector: stock, inspection, invoice, return history only).

## Catalogue (read: any role, write: Admin; DELETE archives, `POST .../restore/`)
`/catalog/categories|subcategories|brands|suppliers|products/`. Product extras: filters, `lookup/?code=`, `adjust-stock/`,
`movements/`, `import/` (CSV, `?dry_run=1`), `export/`, `bulk-update/`, `archive-demo/`.

## Billing (Cashier, Admin)
* `POST /sales/preview/` `{items:[{product,quantity,discount_percent?,discount_amount?}], bill_discount?}` -> server-calculated bill (lines, totals, offers, stock check).
* `POST /sales/invoices/` `{client_uuid, items, customer?, payments:[{method,amount,reference?}], bill_discount?, notes?}` -> invoice (201). Re-sending the same `client_uuid` returns the existing invoice (200) - no duplicate bill, no double stock deduction.
  Payments: cash may exceed the total (change); card/UPI/other may not; a shortfall goes on the customer's credit (needs credit-eligible customer within limit).
* `GET /sales/invoices/` (Cashier: own bills, or exact `?number=`; others all) filters `date_from,date_to,number,customer,cashier,payment_method,has_due`.
* `GET /sales/invoices/{id}/` - `/pdf/` (A4 PDF) - `/escpos/?width=58|80` (raw bytes) - `POST /print-escpos/` (server-side thermal print) -
* `/sales/offers/` (Admin write; others see currently valid offers) - `/sales/returns/` (`POST` needs Admin or `can_process_returns`;
  body `{invoice, lines:[{invoice_item,quantity,restock}], reason, client_uuid, refund_method, replacement_items?, payments?}` - replacement items make it an exchange).

## Customers (Admin all; Cashier read + create; Inspector none)
`/customers/` (`lookup/?q=ID-or-phone`, `{id}/history/`, `{id}/payments/` GET/POST - POST needs Admin or `can_record_credit_payments`).

## Inspection (Admin, Inspector)
`/inspection/stock-checks/` (`{id}/lines/` GET/POST count, `submit/`, `apply/` Admin only) - `/inspection/notes/`.

## Reports (`?export=csv` on tables)
Admin + Inspector: `/reports/sales/?group=day|week|month&from=&to=`, `product-sales/`, `category-sales/`, `low-stock/`, `expiry/?days=`,
`employee-activity/`, `discounts/`, `stock-movements/`. Admin only: `dashboard/`, `inventory-valuation/`, `customer-credit/`.

## Input rules
Phone numbers (customers, employees, suppliers, store): exactly 10 digits, nothing else. Person names (customers, employee first/last name): letters, spaces and . ' - only. Images: max 2 MB.
