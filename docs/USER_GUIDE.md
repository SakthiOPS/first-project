# Counter quick guide

**Starter data:** `python manage.py seed_starter_data` creates 10 categories x 5 brands x 5 products = 250 products (IDs like FRU-001, OIL-014), category shortcut keys and 10 demo customers.


1. Open `/cashier-login`, sign in, press **Billing (POS)**.
2. Scan a barcode (the search box is focused) or press a category shortcut / click a category and click the product. Same product again = quantity +1.
3. Change quantity in the bill table (**F6**), remove a line (**F7**).
4. Customer (**F3**): type ID or phone, or **+ New**. Blank = walk-in.
5. Payment (**F4**): type the amount received (blank = exact). Use **+ Split** for card/UPI + cash, **On credit** for credit customers.
6. **F9** (or Ctrl+Enter) generates the bill. Then choose 80mm / 58mm / A4, **Print**, **Download PDF**, or **Thermal (ESC/POS)**.

| Key | Action | Key | Action |
|---|---|---|---|
| F1 | Help | F8 | Clear bill (asks first) |
| F2 | Search / scan | F9 | Generate bill |
| F3 | Customer | Ctrl+Enter | Generate bill |
| F4 | Amount received | Esc | Close dialog |
| F6 / F7 | Edit qty / remove line | Alt+1..0 | First 10 categories (safe alternative) |
| Ctrl+F V R G C O S B D P H | Fruits, Vegetables, Rice, Grains, Cooking Essentials, Cooking Oils, Snacks, Biscuits, Dairy, Personal Care, Household | Alt+Shift+1..0 | Categories 11-20 |

Browsers may keep some Ctrl combinations for themselves (Ctrl+F find, Ctrl+S save, Ctrl+P print, Ctrl+H history, Ctrl+D bookmark, Ctrl+R reload, Ctrl+O open). Where the browser refuses, use the Alt+number alternative or click the category. In the POS search/scan box Ctrl+C and Ctrl+V ARE the Cooking Essentials / Vegetables shortcuts (use right-click or Shift+Insert to paste a barcode). In other text boxes (quantity, amount, customer) they still copy/paste.
Shortcut keys per category can be changed by Admin in *Categories & brands*.
