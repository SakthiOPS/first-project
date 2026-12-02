# Status, testing report and known limits (all stages)

## What was actually executed in the build sandbox
| Check | Result |
|---|---|
| `billing_core` unit tests (24: reference invoice 603 - 50 = 553 + 27.65 = 580.65, GST modes, rounding, every offer type, discount permissions, payment settlement, allocation fuzz) | **PASSED** |
| A4 PDF generation (ReportLab) incl. multi-page; visual check of the rendered page | **Ran, looked right** |
| ESC/POS bytes and receipt text | **Ran** |
| Python syntax of every file; TypeScript syntax of every frontend file | Passed |

## Written but NOT executed (no Django, MySQL, npm or network in the sandbox)
Django start-up / `check`, migrations, every API endpoint, the ~78 Django test cases (102 tests in total with the 24 above) (`apps/*/tests.py`), MySQL behaviour (check constraints,
row locks, utf8mb4), the whole React app (`npm install`, type-check, build, browser behaviour, keyboard shortcuts), real printers,
package version ranges, Windows batch scripts. **Treat the first run as a debugging session**; send me the
error text and I will fix it. Run `scripts\run_backend_tests.bat` first - the tests will point to most problems.

## Changes in v2
* WhatsApp was removed completely (code, settings field, docs).
* Phone fields accept exactly 10 digits; person-name fields reject digits (browser and server). Profile photo upload (max 2 MB) added.
* **Database changes:** run `python manage.py makemigrations && python manage.py migrate` after updating (adds the profile photo field, removes the old WhatsApp setting).

## Known gaps / honest limits
* **Responsive design / animations / fonts** (Poppins + Inter via npm, bold UI, shadows, POS tabs on phones) are written but not seen in a browser by me; layouts may need small tweaks - send screenshots.
* **Migrations are generated on your machine** by `setup_backend.bat` (cannot be produced without running Django). Commit them afterwards.
* **Keyboard shortcuts:** browsers reserve Ctrl+F/S/P/H/D/R/O. We call `preventDefault`, but it is not guaranteed in every browser; Alt+number
  alternatives and clicking always work. Ctrl+C / Ctrl+V keep copy/paste while typing in a text box. Not tested on real keyboards.
* **Thermal printing:** HTML receipts are sized for 80/58mm via `@page`; ESC/POS output uses code page 437 and "Rs." (the rupee sign is not in printer code pages). Raw printing by printer name needs `pywin32` and the server on the till PC. Untested on real hardware.
* **Demo catalogue:** 328 placeholder products (and the 250-product starter set: brand/product combinations are samples) - prices, GST rates and variants are NOT verified, there are NO barcodes. Replace via Import or "Archive demo products".
* Store phone/address in Settings were copied from your sample invoice: please verify.
* GST is shown as a single GST amount (no CGST/SGST split). No HSN codes, no e-invoice/e-way bill integration, no GST return export.
* Credit payments reduce the customer's overall balance (not matched to individual invoices). No invoice cancellation/void feature (use returns).
* Cashiers see their own invoices in the list; they can open any invoice by typing its exact number (needed for returns).
* No supplier screen, purchase orders/GRN, multi-store, or offline mode. Charts are simple built-in bars (no chart library).
* Tokens are stored in `localStorage` (survives reloads during a shift); see ARCHITECTURE for the trade-off. No lockfiles (`package-lock.json`) yet - `npm install` creates one; commit it.
* Production hardening still to do by you: HTTPS, strong `DJANGO_SECRET_KEY`, a real cache (Redis) for throttling with several workers, serving `media/`, backups.
