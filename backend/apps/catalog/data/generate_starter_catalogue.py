"""Writes starter_catalogue.csv: 10 categories x 5 brands x 5 products = 250 products with Product IDs.
DEMONSTRATION data: prices, GST and pack sizes are placeholders; the brand/product combinations are samples
(some may not exist in real life) - delete or edit what you do not stock. No barcodes are invented.
Fruits and Vegetables have no real brands, so they use NISHA's own quality labels as 'brands'."""
import csv, pathlib

PRICE_FACTORS = [1.00, 1.06, 0.94, 1.12, 0.90]
# prefix, category, unit, tax, stock, min, brands, [(template, pack, base_price)]
DATA = [
 ("FRU", "Fruits", "kg", 0, 25, 5, ["NISHA Fresh", "NISHA Select", "NISHA Premium", "NISHA Organic", "NISHA Value"],
  [("Apple Shimla", "1 kg", 220), ("Banana Robusta", "1 dozen", 60), ("Orange Nagpur", "1 kg", 110), ("Grapes Green Seedless", "500 g", 70), ("Pomegranate Bhagwa", "1 kg", 180)]),
 ("VEG", "Vegetables", "kg", 0, 25, 5, ["NISHA Fresh", "NISHA Select", "NISHA Premium", "NISHA Organic", "NISHA Value"],
  [("Tomato Hybrid", "1 kg", 40), ("Onion Red", "1 kg", 35), ("Potato", "1 kg", 38), ("Carrot Ooty", "1 kg", 60), ("Beans French", "500 g", 40)]),
 ("RIC", "Rice", "pack", 5, 40, 10, ["India Gate", "Daawat", "Kohinoor", "Fortune", "24 Mantra Organic"],
  [("Basmati Rice", "1 kg", 120), ("Basmati Rice", "5 kg", 560), ("Brown Rice", "1 kg", 95), ("Sona Masoori Rice", "5 kg", 300), ("Idli Rice", "1 kg", 55)]),
 ("GRN", "Grains and Pulses", "pack", 0, 40, 10, ["Tata Sampann", "24 Mantra Organic", "Organic Tattva", "Aashirvaad", "Fortune"],
  [("Toor Dal", "1 kg", 160), ("Moong Dal", "1 kg", 130), ("Urad Dal", "1 kg", 140), ("Chana Dal", "1 kg", 105), ("Wheat Atta", "5 kg", 240)]),
 ("OIL", "Cooking Oils", "pack", 5, 40, 10, ["Fortune", "Saffola", "Sundrop", "Dhara", "Gemini"],
  [("Sunflower Oil", "1 L", 145), ("Sunflower Oil", "5 L", 700), ("Groundnut Oil", "1 L", 215), ("Rice Bran Oil", "1 L", 150), ("Gingelly Oil", "500 ml", 230)]),
 ("ESS", "Cooking Essentials", "pack", 5, 40, 10, ["Tata Sampann", "Aachi", "MTR", "Everest", "Catch"],
  [("Turmeric Powder", "100 g", 35), ("Red Chilli Powder", "200 g", 55), ("Coriander Powder", "200 g", 45), ("Sambar Powder", "200 g", 65), ("Garam Masala", "100 g", 75)]),
 ("SNK", "Snacks", "pack", 12, 40, 10, ["Lay's", "Kurkure", "Bingo", "Haldiram's", "Balaji"],
  [("Masala Chips", "50 g", 20), ("Salted Chips", "50 g", 20), ("Namkeen Mixture", "200 g", 50), ("Aloo Bhujia", "200 g", 55), ("Crunchy Puffs", "90 g", 20)]),
 ("BIS", "Biscuits", "pack", 18, 40, 10, ["Parle", "Britannia", "Sunfeast", "Mondelez", "Unibic"],
  [("Glucose Biscuit", "100 g", 10), ("Cream Biscuit", "100 g", 25), ("Butter Cookies", "150 g", 30), ("Salted Cracker Biscuit", "100 g", 20), ("Marie Biscuit", "250 g", 40)]),
 ("DAI", "Dairy Products", "pack", 0, 50, 15, ["Aavin", "Amul", "Heritage", "Arokya", "Nandini"],
  [("Toned Milk", "500 ml", 25), ("Curd", "400 g", 38), ("Butter", "100 g", 58), ("Paneer", "200 g", 85), ("Ghee", "200 ml", 140)]),
 ("PCR", "Personal Care", "pcs", 18, 40, 10, ["Lux", "Dettol", "Colgate", "Clinic Plus", "Dove"],
  [("Bath Soap", "100 g", 40), ("Shampoo", "340 ml", 190), ("Toothpaste", "200 g", 110), ("Body Lotion", "200 ml", 180), ("Hair Oil", "200 ml", 90)]),
]
rows = []
for prefix, cat, unit, tax, stock, mn, brands, templates in DATA:
    n = 0
    for b, brand in enumerate(brands):
        for name, pack, price in templates:
            n += 1
            sell = round(price * PRICE_FACTORS[b])
            rows.append({"sku": f"{prefix}-{n:03d}", "name": f"{brand} {name} {pack}", "category": cat, "subcategory": "", "brand": brand, "barcode": "",
                         "unit": unit, "pack_size": pack, "purchase_price": round(sell * 0.85, 2), "selling_price": sell, "tax_rate": tax,
                         "min_stock": mn, "opening_stock": stock, "expiry_date": "", "batch_number": "", "offer_eligible": "yes", "is_demo": "yes"})
out = pathlib.Path(__file__).with_name("starter_catalogue.csv")
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print(len(rows), "products")
