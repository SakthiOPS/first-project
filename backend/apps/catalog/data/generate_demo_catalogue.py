"""Generates demo_catalogue.csv (run:  python generate_demo_catalogue.py).

EVERYTHING here is DEMONSTRATION data. Prices, tax rates and pack sizes are placeholders, there
are NO barcodes (real barcodes must be scanned/entered by you) and brand/variant names may not
match what you actually stock. Review, then replace via Admin > Products > Import.
"""
import csv
import pathlib

rows = []


def add(category, name, price, unit="pcs", pack="", tax=5, brand="", sub="", stock=40, minstock=10):
    rows.append({
        "sku": "", "name": name, "category": category, "subcategory": sub, "brand": brand, "barcode": "",
        "unit": unit, "pack_size": pack, "purchase_price": round(price * 0.85, 2), "selling_price": price,
        "tax_rate": tax, "min_stock": minstock, "opening_stock": stock, "expiry_date": "", "batch_number": "",
        "offer_eligible": "yes", "is_demo": "yes",
    })


for n, p in [("Apple", 220), ("Banana", 60), ("Orange", 110), ("Mango", 140), ("Grapes Green", 120), ("Pomegranate", 180),
             ("Papaya", 50), ("Watermelon", 35), ("Pineapple", 70), ("Guava", 80), ("Sapota", 90), ("Muskmelon", 60)]:
    add("Fruits", n, p, "kg", "1 kg", 0, stock=25, minstock=5)
for n, p in [("Tomato", 40), ("Onion", 35), ("Potato", 38), ("Carrot", 60), ("Beans", 70), ("Brinjal", 45), ("Cabbage", 30),
             ("Cauliflower", 50), ("Ladies Finger", 55), ("Cucumber", 35), ("Drumstick", 90), ("Beetroot", 50)]:
    add("Vegetables", n, p, "kg", "1 kg", 0, stock=25, minstock=5)
for n, p, pk in [("Ponni Rice", 62, "1 kg"), ("Ponni Rice", 300, "5 kg"), ("Sona Masoori Rice", 58, "1 kg"), ("Sona Masoori Rice", 560, "10 kg"),
                 ("Basmati Rice", 120, "1 kg"), ("Idli Rice", 55, "1 kg"), ("Raw Rice", 50, "1 kg"), ("Boiled Rice", 52, "1 kg"),
                 ("Brown Rice", 95, "1 kg"), ("Rice Flour", 48, "1 kg"), ("Poha (Flattened Rice)", 60, "500 g"), ("Ponni Rice", 1450, "25 kg")]:
    add("Rice", n + " " + pk, p, "pack", pk, 5)
for n, p in [("Toor Dal", 160), ("Moong Dal", 130), ("Urad Dal", 140), ("Chana Dal", 105), ("Masoor Dal", 95), ("Green Gram", 120),
             ("Chickpeas (Kabuli)", 140), ("Rajma", 150), ("Wheat Atta", 48), ("Ragi Flour", 70), ("Besan", 90), ("Sooji (Rava)", 52)]:
    add("Grains and Pulses", n + " 1 kg", p, "pack", "1 kg", 0)
for b, n, p, pk in [("Fortune", "Sunflower Oil", 145, "1 L"), ("Gold Winner", "Sunflower Oil", 150, "1 L"), ("Saffola", "Gold Blended Oil", 190, "1 L"),
                    ("Sundrop", "Sunflower Oil", 148, "1 L"), ("Dhara", "Groundnut Oil", 215, "1 L"), ("Idhayam", "Gingelly Oil", 230, "500 ml"),
                    ("Parachute", "Coconut Oil", 120, "500 ml"), ("Freedom", "Sunflower Oil", 146, "1 L"), ("Gemini", "Sunflower Oil", 147, "1 L"),
                    ("Patanjali", "Mustard Oil", 160, "1 L"), ("Fortune", "Rice Bran Oil", 150, "1 L")]:
    add("Cooking Oils", f"{b} {n} {pk}", p, "pack", pk, 5, brand=b)
for n, p, pk in [("Iodised Salt", 25, "1 kg"), ("Sugar", 45, "1 kg"), ("Turmeric Powder", 35, "100 g"), ("Red Chilli Powder", 55, "200 g"),
                 ("Coriander Powder", 45, "200 g"), ("Mustard Seeds", 30, "100 g"), ("Cumin Seeds", 60, "100 g"), ("Tamarind", 55, "250 g"),
                 ("Jaggery", 70, "500 g"), ("Black Pepper", 90, "100 g"), ("Sambar Powder", 65, "200 g"), ("Garam Masala", 75, "100 g")]:
    add("Cooking Essentials", n + " " + pk, p, "pack", pk, 5)
snacks = ["Potato Chips Classic Salted", "Potato Chips Masala", "Corn Puffs Masala", "Aloo Bhujia", "Mixture", "Murukku", "Ribbon Pakoda",
          "Banana Chips", "Tapioca Chips", "Peanut Chikki", "Roasted Peanuts", "Salted Cashew", "Popcorn Butter", "Namkeen Sev", "Khakhra",
          "Nachos Cheese", "Roasted Chana", "Dry Fruit Mixture", "Pani Puri Kit", "Instant Noodles Masala", "Instant Noodles Chicken",
          "Cup Noodles", "Rice Murukku", "Thattai", "Kara Boondi", "Omapodi", "Corn Flakes Snack", "Soya Sticks", "Tortilla Chips", "Cream Roll"]
for i, n in enumerate(snacks):
    add("Snacks", n, 10 + (i % 6) * 10 + (i % 3) * 5, "pack", ["30 g", "50 g", "100 g", "200 g"][i % 4], 12 if i % 2 else 5)
for b, n in [("Parle", "Parle-G"), ("Britannia", "Good Day Butter"), ("Britannia", "Marie Gold"), ("Mondelez", "Oreo"), ("Sunfeast", "Dark Fantasy"),
             ("Parle", "Monaco"), ("Britannia", "Bourbon"), ("Britannia", "50-50"), ("Parle", "Krackjack"), ("Britannia", "Little Hearts"),
             ("Britannia", "Milk Bikis"), ("Sunfeast", "Mom's Magic"), ("Unibic", "Choco Chip Cookies"), ("Priyagold", "Butter Delite"),
             ("Cremica", "Cream Biscuit")]:
    add("Biscuits", f"{n} Biscuit", 10 + (len(n) % 5) * 10, "pack", "100 g", 18, brand=b)
for br in ["Aavin", "Amul", "Heritage", "Arokya"]:
    for kind in ["Toned", "Full Cream"]:
        for sz, pr in [("500 ml", 28), ("1 L", 54)]:
            add("Dairy Products", f"{br} {kind} Milk {sz}", pr, "pack", sz, 0, brand=br, sub="Milk", stock=60, minstock=20)
    for sz, pr in [("200 g", 20), ("400 g", 38), ("500 g", 45)]:
        add("Dairy Products", f"{br} Curd {sz}", pr, "pack", sz, 0, brand=br, sub="Curd", stock=40)
    add("Dairy Products", f"{br} Paneer 200 g", 85, "pack", "200 g", 5, brand=br, sub="Paneer")
    for sz, pr in [("100 g", 58), ("500 g", 285)]:
        add("Dairy Products", f"{br} Butter {sz}", pr, "pack", sz, 12, brand=br, sub="Butter")
    add("Dairy Products", f"{br} Cheese Slices 200 g", 130, "pack", "200 g", 12, brand=br, sub="Cheese")
    for sz, pr in [("200 ml", 140), ("500 ml", 320)]:
        add("Dairy Products", f"{br} Ghee {sz}", pr, "pack", sz, 12, brand=br, sub="Ghee")
bakery = ["White Bread", "Brown Bread", "Sweet Bread", "Milk Bread", "Burger Buns", "Hot Dog Buns", "Pav", "Rusk", "Plain Cake", "Fruit Cake",
          "Chocolate Cake Slice", "Cream Bun", "Jam Bun", "Veg Puff", "Egg Puff", "Cookies Butter", "Cookies Choco", "Muffin", "Doughnut", "Pizza Base"]
for i, n in enumerate(bakery):
    add("Bakery Products", n, 15 + (i % 7) * 8, "pcs", "", 5 if i < 8 else 12, stock=20, minstock=5)
for n, p, pk in [("Tea Powder", 120, "250 g"), ("Instant Coffee", 150, "50 g"), ("Orange Juice", 40, "200 ml"), ("Mango Drink", 20, "200 ml"),
                 ("Cola", 40, "750 ml"), ("Lemon Soda", 20, "300 ml"), ("Packaged Drinking Water", 20, "1 L"), ("Malt Health Drink", 280, "500 g"),
                 ("Chocolate Health Drink", 260, "500 g"), ("Coconut Water", 40, "200 ml")]:
    add("Beverages", n + " " + pk, p, "pack", pk, 12 if "Water" not in n else 18)
for n, p in [("Milk Chocolate Bar", 40), ("Dark Chocolate Bar", 90), ("Chocolate Wafer", 10), ("Caramel Toffee", 5), ("Mint Candy", 2),
             ("Jelly Candy Pack", 20), ("Chocolate Eclairs Pack", 50), ("Lollipop", 5), ("Gems Candy", 10), ("Hazelnut Spread", 180)]:
    add("Chocolates and Confectionery", n, p, "pcs", "", 18)
pc = {"Soap": ["Beauty Soap", "Antiseptic Soap", "Sandal Soap", "Neem Soap", "Glycerin Soap", "Lemon Soap", "Baby Soap", "Coconut Soap", "Aloe Soap", "Charcoal Soap"],
      "Shampoo": ["Anti-Dandruff Shampoo", "Herbal Shampoo", "Silky Shampoo", "Sachet Shampoo", "Kids Shampoo", "Hair Oil Coconut", "Hair Oil Amla", "Conditioner", "Hair Serum", "Hair Gel"],
      "Oral Care": ["Toothpaste Fresh Gel", "Toothpaste Herbal", "Toothpaste Whitening", "Toothbrush Soft", "Toothbrush Medium", "Mouthwash", "Tongue Cleaner", "Dental Floss", "Toothpaste Kids", "Toothpowder"],
      "Skin Care": ["Face Wash", "Moisturiser Cream", "Body Lotion", "Sunscreen", "Talcum Powder", "Lip Balm", "Face Pack", "Petroleum Jelly", "Deodorant", "Shaving Cream"]}
for sub, names in pc.items():
    for i, n in enumerate(names):
        add("Personal Care", n + " (demo)", 30 + i * 12, "pcs", "", 18, sub=sub)
for i, n in enumerate(["Detergent Powder 1 kg", "Detergent Powder 500 g", "Liquid Detergent 1 L", "Dishwash Liquid 500 ml", "Dishwash Bar", "Floor Cleaner 1 L",
                       "Toilet Cleaner 500 ml", "Glass Cleaner", "Bathroom Cleaner", "Phenyl 1 L", "Bleach", "Scrub Pad", "Garbage Bags", "Naphthalene Balls",
                       "Room Freshener", "Mosquito Coil", "Mosquito Repellent Liquid", "Washing Soap Bar", "Fabric Softener", "Cleaning Brush"]):
    add("Household Cleaning", n, 25 + i * 9, "pcs", "", 18)
for i, n in enumerate(["Baby Diapers S", "Baby Diapers M", "Baby Diapers L", "Baby Wipes", "Baby Powder", "Baby Oil", "Baby Lotion", "Baby Shampoo", "Infant Cereal", "Feeding Bottle"]):
    add("Baby Care", n, 80 + i * 40, "pack", "", 18)
for i, n in enumerate(["Frozen Green Peas", "Frozen Sweet Corn", "Frozen Mixed Veg", "Frozen French Fries", "Frozen Paratha", "Frozen Veg Nuggets", "Frozen Samosa", "Ice Cream Vanilla Tub", "Ice Cream Choco Bar", "Frozen Chicken Nuggets"]):
    add("Frozen Foods", n, 60 + i * 18, "pack", "", 12)
for i, n in enumerate(["Notebook 100 Pages", "Notebook 200 Pages", "Ball Pen Blue", "Ball Pen Black", "Pencil Pack", "Eraser", "Sharpener", "Geometry Box", "Glue Stick", "Marker Pen"]):
    add("Stationery", n, 8 + i * 9, "pcs", "", 12)
for i, n in enumerate(["Camphor", "Agarbatti Pack", "Pooja Oil 500 ml", "Cotton Wicks", "Kumkum", "Turmeric (Pooja)", "Sandal Powder", "Pooja Matchbox", "Sambrani Cups", "Coconut"]):
    add("Pooja Essentials", n, 10 + i * 8, "pcs", "", 5)
for i, n in enumerate(["Dog Food Dry 1 kg", "Dog Food Wet", "Cat Food Dry 1 kg", "Cat Litter", "Pet Shampoo", "Dog Biscuits", "Pet Bowl", "Dog Leash", "Bird Seed Mix", "Fish Food"]):
    add("Pet Care", n, 60 + i * 35, "pcs", "", 18)
for i, n in enumerate(["LED Bulb 9W", "Matchbox Pack", "Candles Pack", "Batteries AA Pack", "Extension Board", "Plastic Bucket", "Plastic Mug", "Steel Water Bottle", "Lunch Box", "Dustbin Small"]):
    add("Home Essentials", n, 20 + i * 25, "pcs", "", 18)

out = pathlib.Path(__file__).with_name("demo_catalogue.csv")
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
from collections import Counter
print(len(rows), "rows"); print(Counter(r["category"] for r in rows))
