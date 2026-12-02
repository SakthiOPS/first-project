# Financial definitions

* **Billed (gross) sales** - sum of invoice grand totals: includes GST, after discounts.
* **Discounts** - sum of discounts given (offers + manual + bill discounts).
* **GST (tax)** - sum of GST on invoices.
* **Refunds** - value of returned/exchanged goods (goods value, incl. GST).
* **Net sales** - billed sales - refunds.
* **Product cost** - purchase price recorded when the sale was made x quantity sold, minus the cost of restocked returns.
* **Estimated gross profit** - (sales excluding GST - returned sales excluding GST) - product cost. An estimate: it depends on the purchase prices you entered and ignores rent, wages etc.
* **Inventory value** - current stock x purchase price (active products).
* All dates use the store's local date (`business_date`), stored on each invoice/return, so reports never depend on MySQL time-zone tables.

# Billing rules

* Money is `Decimal`; every line's discount and GST is rounded to paise (half-up) and totals are sums of the rounded lines. Optional round-to-rupee on the grand total.
* GST is added on top of the price by default (matches your sample invoice: 553.00 + 5% = 580.65). A setting switches to GST-inclusive prices.
* One discount per line: the best offer **or** a manual discount (manual replaces the offer). A bill-level discount cannot be combined with offers or line discounts.
* Offers: percentage, fixed rupees off per unit, buy X get Y free; scoped to a product, a category or all eligible products; min quantity, min bill amount, max discount, start/end dates, optional "authorised staff only".
* Fixed offers are per unit; buy-X-get-Y gives `floor(qty / (X+Y)) x Y` units free.
* Returns refund each unit proportionally to what was actually paid (including discount); the final unit takes the rounding remainder so the total refunded never exceeds the amount paid.
