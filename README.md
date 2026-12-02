# NISHA SUPERMARKET - POS Billing, Inventory & Credit System

React (Vite, TypeScript, Tailwind) + Django REST Framework + MySQL. Internal system with three role logins:
**Admin** `/admin-login`, **Inspector** `/inspector-login`, **Cashier** `/cashier-login`.

> **Read `docs/STATUS.md` first.** All six stages are written, but the full application has **not been run** yet
> (the build sandbox had no internet, MySQL or package installs). Only the pure billing maths (24 tests) and the
> PDF / receipt generators were actually executed. Expect a first round of small fixes when you run it on Windows.

## What is included

| Stage | Content |
|---|---|
| 1 | Project structure, `.env` config, MySQL models, 3 role logins (JWT, throttling, forced password change), role permissions on every API call, initial accounts command, audit log, store settings |
| 2 | Products/categories/brands/subcategories UI, image upload, archive-not-delete, stock ledger, CSV import (validate-first) / export / bulk update, 328-product demo catalogue |
| 3 | Full-screen keyboard-first **POS**: category shortcuts (Ctrl+F ... with Alt+number fallbacks), barcode scan with duplicate-scan guard, server-side bill preview, decimal-safe billing engine, GST, offers, split payments, change, credit |
| 4 | Invoice built in code: HTML/CSS A4 (screen + print), **Python PDF** (ReportLab), 80mm / 58mm HTML receipts, **ESC/POS** bytes + server-side raw printing |
| 5 | Customers (IDs `CUS-1001`...), credit limits and payments, offers module, returns and exchanges (partial, restock, refund to cash or credit, exchange invoice) |
| 6 | Admin dashboard with charts, reports (daily/weekly/monthly, category, product, discounts, employees, low stock, expiry, valuation, credit) with CSV export, audit-log screens, Inspector stock verification (count -> submit -> Admin approval), employee management, settings, automated tests, documentation |

The invoice is **not** an image: it is drawn from live data. Only your logo is used as an image.
The cartoon footer in your reference picture is **not** reproduced (copyrighted characters); the footer is a
configurable banner image (Settings) or a plain green "Thank You ... Visit Again!" band.

## Quick start (Windows) - details in `docs/SETUP_WINDOWS.md`

1. Install Python 3.12, Node.js 20 LTS, MySQL 8.
2. Edit the password in `scripts\create_database.sql`, run it in MySQL.
3. `scripts\setup_backend.bat` (first run creates `backend\.env` - edit `DB_PASSWORD`, run again; it also creates the initial accounts).
4. `scripts\seed_demo_catalogue.bat` (optional demo products), `scripts\setup_frontend.bat`.
5. `scripts\run_backend.bat` and `scripts\run_frontend.bat`; open http://localhost:5173/admin-login.

## Development logins (forced to change at first sign-in)

Admin `Nithish` · Inspector `SakthivelInspector` · Cashier `Sakthivel`. Initial passwords are the ones you specified;
they sit only in your local `backend\.env` (from `.env.example`) and are stored hashed. **Never use them in production**
(use `python manage.py create_initial_accounts --interactive --allow-production`).

## Folders
`backend/` Django (apps: core, accounts, catalog, customers, sales, inspection, reports) - `frontend/` React app -
`scripts/` Windows helpers - `docs/` SETUP_WINDOWS, ARCHITECTURE, API, REPORTS, USER_GUIDE, STATUS.
