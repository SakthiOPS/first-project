import random
from decimal import Decimal
from apps.catalog.models import Category, Brand, Product, StockMovement, apply_stock_movement

random.seed(7)

BRANDS = ["FreshFarm", "Golden Harvest", "Sunrise", "Royal Choice", "Green Valley", "Pure Life",
          "Tasty Bite", "Daily Fresh", "Star Select", "Natures Best", "Happy Home", "Silver Spoon",
          "Blue Ocean", "Village Basket", "Premium Pick", "Everyday Value"]

CATALOG = {
    "Rice & Grains": ["Raw Rice", "Boiled Rice", "Basmati Rice", "Idli Rice", "Ragi Flour", "Wheat Flour", "Rice Flour", "Rava", "Poha"],
    "Pulses": ["Toor Dal", "Moong Dal", "Urad Dal", "Chana Dal", "Masoor Dal", "Green Gram", "Chickpeas", "Rajma", "Black Gram"],
    "Oils & Ghee": ["Sunflower Oil", "Groundnut Oil", "Coconut Oil", "Gingelly Oil", "Palm Oil", "Rice Bran Oil", "Ghee", "Vanaspati", "Mustard Oil"],
    "Spices & Masala": ["Turmeric Powder", "Chilli Powder", "Coriander Powder", "Sambar Powder", "Garam Masala", "Pepper", "Cumin", "Mustard Seeds", "Fennel Seeds"],
    "Snacks & Biscuits": ["Cream Biscuit", "Marie Biscuit", "Potato Chips", "Mixture", "Murukku", "Namkeen", "Cookies", "Rusk", "Wafers"],
    "Beverages": ["Tea Powder", "Coffee Powder", "Health Drink", "Soft Drink", "Fruit Juice", "Soda", "Energy Drink", "Green Tea", "Milk Powder"],
    "Dairy & Bakery": ["Milk", "Curd", "Butter", "Cheese", "Paneer", "Bread", "Bun", "Cake", "Cream"],
    "Personal Care": ["Bath Soap", "Shampoo", "Toothpaste", "Toothbrush", "Face Cream", "Hair Oil", "Talcum Powder", "Face Wash", "Deodorant"],
    "Household & Cleaning": ["Detergent Powder", "Dish Wash Liquid", "Floor Cleaner", "Toilet Cleaner", "Phenyl", "Scrub Pad", "Agarbatti", "Mosquito Coil", "Garbage Bag"],
    "Sugar, Salt & Dry Fruits": ["Sugar", "Jaggery", "Salt", "Cashew", "Almond", "Raisins", "Dates", "Groundnut", "Dry Coconut"],
}
SIZES = ["100 g", "250 g", "500 g", "1 kg", "2 kg", "5 kg"]
MULT = [1, 2, 4, 8, 15, 35]
PER_BRAND = 20

cats = {}
for i, name in enumerate(CATALOG):
    cats[name], _ = Category.objects.get_or_create(name=name, defaults={"display_order": i + 1})
brands = [Brand.objects.get_or_create(name=n)[0] for n in BRANDS]

rows = []
for cat_name, items in CATALOG.items():
    for item in items:
        base = random.randint(15, 60)
        for size, m in zip(SIZES, MULT):
            rows.append((cat_name, item, size, base * m))
random.shuffle(rows)

created = 0
for idx, (cat_name, item, size, cost) in enumerate(rows):
    brand = brands[idx // PER_BRAND] if idx < len(brands) * PER_BRAND else None
    name = f"{brand.name + ' ' if brand else ''}{item} {size}"
    if Product.objects.filter(name=name).exists():
        continue
    purchase = Decimal(cost)
    selling = (purchase * Decimal("1.15")).quantize(Decimal("0.01"))
    p = Product.objects.create(
        name=name, brand=brand, category=cats[cat_name], unit="pack", pack_size=size,
        purchase_price=purchase, selling_price=selling,
        tax_rate=random.choice([Decimal("0"), Decimal("5"), Decimal("12"), Decimal("18")]),
        min_stock=Decimal("10"),
    )
    apply_stock_movement(product_id=p.pk, quantity_change=random.randint(20, 200),
                         movement_type=StockMovement.Type.OPENING, note="Seed data")
    created += 1

print("Created:", created, "| Total products:", Product.objects.count(),
      "| Categories:", Category.objects.count(), "| Brands:", Brand.objects.count())
