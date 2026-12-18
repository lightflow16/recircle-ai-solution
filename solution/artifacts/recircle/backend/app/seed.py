"""Deterministic synthetic seed (random seed 42). Run: python -m app.seed

Creates schema, reference data, ~900 orders / ~1,400 lines over 180 days, policy and product
embeddings, 3 recalls, and ~140 historical returns processed through the real workflow
(fallback mode) with simulated human decisions, then back-dated for dashboard history.
"""
from __future__ import annotations

import random
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import llm
from .actions import create_return, decide, dispute
from .config import POLICY_VERSION
from .db import J, execute, executemany, meta_set, pool, q, q1, vec
from .reference import POLICIES
from .scenarios import SCENARIOS
from .workflow import drain, run as run_workflow

RNG = random.Random(42)
NOW = datetime.now(timezone.utc).replace(microsecond=0)

STORES = [
    ("MUM-01", "ReCircle Bandra", "Mumbai", "West", "store"), ("DEL-01", "ReCircle Connaught Place", "New Delhi", "North", "store"),
    ("BLR-01", "ReCircle Indiranagar", "Bengaluru", "South", "store"), ("CHN-01", "ReCircle T. Nagar", "Chennai", "South", "store"),
    ("HYD-01", "ReCircle Banjara Hills", "Hyderabad", "South", "store"), ("PUN-01", "ReCircle Koregaon Park", "Pune", "West", "store"),
    ("KOL-01", "ReCircle Park Street", "Kolkata", "East", "store"), ("AMD-01", "ReCircle SG Highway", "Ahmedabad", "West", "store"),
    ("JAI-01", "ReCircle MI Road", "Jaipur", "North", "store"), ("COK-01", "ReCircle MG Road", "Kochi", "South", "store"),
    ("RC-CHN", "Central Returns Centre Sriperumbudur", "Chennai", "South", "returns_centre"),
    ("ECOM", "E-commerce Fulfilment Bhiwandi", "Mumbai", "West", "ecommerce"),
]

# id, name, country, rtv_days, credit_pct, accepts_opened, accepts_defects, logistics_cost
SUPPLIERS = [
    ("SUP-01", "Tirupur Knitwear Co.", "India", 60, 0.90, False, True, 80),
    ("SUP-02", "Ludhiana Outerwear Pvt Ltd", "India", 90, 0.95, False, True, 80),
    ("SUP-03", "Jaipur Ethnic Weaves", "India", 45, 0.85, False, True, 70),
    ("SUP-04", "Shenzhen Sonic Devices Ltd", "China", 60, 0.80, True, True, 100),
    ("SUP-05", "Noida Electronics Assembly", "India", 45, 0.75, True, True, 90),
    ("SUP-06", "Moradabad Homecraft", "India", 60, 0.90, False, True, 120),
    ("SUP-07", "Firozabad Glass Works", "India", 30, 0.85, False, True, 110),
    ("SUP-08", "Baddi Personal Care Labs", "India", 30, 0.70, False, True, 60),
]

# subcategory, code, name, brand, price, unit_cost, supplier, premium, battery, key
CATALOG = {
    "apparel": [
        ("jacket", "JKT", "Ridgeway Quilted Puffer Jacket", "Ridgeway", 3000, 1400, "SUP-02", True, False, "jacket_repair"),
        ("jacket", "JKT", "Ridgeway Leather Biker Jacket", "Ridgeway", 8999, 4300, "SUP-02", True, False, None),
        ("jacket", "JKT", "Northline Denim Jacket", "Northline", 2499, 1150, "SUP-02", False, False, None),
        ("jeans", "JNS", "Denimora Indigo Slim Fit Jeans", "Denimora", 2299, 1100, "SUP-01", False, False, "jeans_standard"),
        ("jeans", "JNS", "Denimora Relaxed Straight Jeans", "Denimora", 1999, 950, "SUP-01", False, False, None),
        ("jeans", "JNS", "Denimora High Rise Mom Jeans", "Denimora", 2199, 1050, "SUP-01", False, False, None),
        ("kurta", "KRT", "Sutra Cotton Straight Kurta", "Sutra", 1299, 560, "SUP-03", False, False, None),
        ("kurta", "KRT", "Sutra Chanderi Silk Kurta", "Sutra", 2799, 1250, "SUP-03", False, False, None),
        ("kurta", "KRT", "Sutra Embroidered Anarkali Kurta", "Sutra", 3999, 1850, "SUP-03", True, False, None),
        ("swimwear", "SWM", "Ocean Line Racerback Swimsuit", "Ocean Line", 1799, 760, "SUP-01", False, False, "swim_hygiene"),
        ("swimwear", "SWM", "Ocean Line Board Shorts", "Ocean Line", 1199, 480, "SUP-01", False, False, None),
        ("innerwear", "INN", "Softwear Cotton Briefs Pack of 3", "Softwear", 699, 260, "SUP-01", False, False, None),
        ("innerwear", "INN", "Softwear Seamless Bralette", "Softwear", 999, 390, "SUP-01", False, False, None),
        ("tshirt", "TSH", "Basics Organic Cotton Crew T-shirt", "Basics", 799, 300, "SUP-01", False, False, None),
        ("tshirt", "TSH", "Basics Pique Polo T-shirt", "Basics", 1199, 470, "SUP-01", False, False, None),
        ("tshirt", "TSH", "Basics Graphic Oversized T-shirt", "Basics", 999, 380, "SUP-01", False, False, None),
        ("dress", "DRS", "Soirée Sequinned Party Dress", "Soirée", 3499, 1600, "SUP-03", False, False, "dress_dispute"),
        ("dress", "DRS", "Soirée Linen Midi Dress", "Soirée", 2599, 1150, "SUP-03", False, False, None),
        ("saree", "SAR", "Kanchi Kanjeevaram Silk Saree", "Kanchi", 12999, 6900, "SUP-03", True, False, None),
        ("saree", "SAR", "Kanchi Printed Georgette Saree", "Kanchi", 1899, 820, "SUP-03", False, False, None),
    ],
    "small_electronics": [
        ("earbuds", "EBD", "Sonora Pulse Pro Wireless Earbuds", "Sonora", 4999, 2600, "SUP-04", False, True, "earbuds_test"),
        ("earbuds", "EBD", "Sonora Pulse Lite Earbuds", "Sonora", 1999, 950, "SUP-04", False, True, None),
        ("earbuds", "EBD", "Sonora AirFit Sport Earbuds", "Sonora", 2999, 1450, "SUP-04", False, True, None),
        ("power_bank", "PWB", "VoltCell 20000 mAh Power Bank", "VoltCell", 1899, 900, "SUP-05", False, True, "recall_powerbank"),
        ("power_bank", "PWB", "VoltCell Slim 10000 mAh Power Bank", "VoltCell", 1299, 610, "SUP-05", False, True, None),
        ("trimmer", "TRM", "EdgePro Beard Trimmer", "EdgePro", 1799, 820, "SUP-05", False, True, None),
        ("trimmer", "TRM", "EdgePro 7-in-1 Grooming Kit", "EdgePro", 2999, 1400, "SUP-05", False, True, None),
        ("smartwatch", "SWT", "Tempo Fit AMOLED Smartwatch", "Tempo", 5999, 3000, "SUP-04", True, True, None),
        ("smartwatch", "SWT", "Tempo Active Fitness Band", "Tempo", 2499, 1150, "SUP-04", False, True, None),
        ("speaker", "SPK", "BoomBox Mini Bluetooth Speaker", "BoomBox", 2499, 1150, "SUP-04", False, True, None),
        ("speaker", "SPK", "BoomBox Party Speaker", "BoomBox", 7999, 4100, "SUP-04", True, True, None),
        ("headphones", "HPH", "Studio ANC Wireless Headphones", "Studio", 8999, 4600, "SUP-04", True, True, None),
        ("headphones", "HPH", "Studio Wired Headphones", "Studio", 1499, 640, "SUP-04", False, False, None),
        ("charger", "CHG", "VoltCell 65W GaN Fast Charger", "VoltCell", 1999, 900, "SUP-05", False, False, None),
        ("charger", "CHG", "VoltCell Wireless Charging Pad", "VoltCell", 1499, 680, "SUP-05", False, False, None),
        ("mouse", "MSE", "Glide Wireless Mouse", "Glide", 999, 430, "SUP-05", False, True, None),
        ("mouse", "MSE", "Glide Ergonomic Vertical Mouse", "Glide", 1799, 820, "SUP-05", False, True, None),
        ("keyboard", "KBD", "Glide Compact Mechanical Keyboard", "Glide", 3499, 1650, "SUP-05", False, False, None),
        ("hair_dryer", "HDR", "AeroStyle Ionic Hair Dryer", "AeroStyle", 2299, 1050, "SUP-05", False, False, None),
        ("camera", "CAM", "Sonora Action Camera Lite", "Sonora", 6999, 3600, "SUP-04", True, True, None),
    ],
    "homeware": [
        ("glassware", "GLS", "Firoza Crystal Tumbler Set of 6", "Firoza", 1499, 640, "SUP-07", False, False, None),
        ("glassware", "GLS", "Firoza Wine Glass Pair", "Firoza", 1299, 560, "SUP-07", False, False, None),
        ("glassware", "GLS", "Firoza Borosilicate Storage Jar Set", "Firoza", 999, 420, "SUP-07", False, False, None),
        ("cookware", "CKW", "Tavaa Tri-ply Steel Kadai", "Tavaa", 2499, 1150, "SUP-06", False, False, None),
        ("cookware", "CKW", "Tavaa Cast Iron Skillet", "Tavaa", 1999, 900, "SUP-06", False, False, None),
        ("cookware", "CKW", "Tavaa Non-stick Cookware Set", "Tavaa", 4499, 2100, "SUP-06", False, False, None),
        ("bedsheet", "BDS", "Nidra Cotton Double Bedsheet Set", "Nidra", 1799, 780, "SUP-06", False, False, None),
        ("bedsheet", "BDS", "Nidra Percale King Bedsheet", "Nidra", 2999, 1350, "SUP-06", False, False, None),
        ("bedsheet", "BDS", "Nidra Block Print Single Bedsheet", "Nidra", 999, 420, "SUP-06", False, False, None),
        ("lamp", "LMP", "Lumen Arc Brass Floor Lamp", "Lumen", 3499, 1600, "SUP-06", False, False, "lamp_missing"),
        ("lamp", "LMP", "Lumen Ceramic Table Lamp", "Lumen", 1999, 880, "SUP-06", False, False, None),
        ("lamp", "LMP", "Lumen Rattan Pendant Lamp", "Lumen", 2599, 1150, "SUP-06", False, False, None),
        ("kettle", "KTL", "Tavaa Steel Electric Kettle 1.5 L", "Tavaa", 1499, 650, "SUP-06", False, False, None),
        ("kettle", "KTL", "Tavaa Glass Electric Kettle", "Tavaa", 1999, 880, "SUP-06", False, False, "recall_kettle"),
        ("cushion", "CSH", "Nidra Velvet Cushion Covers Set of 5", "Nidra", 899, 360, "SUP-06", False, False, None),
        ("cushion", "CSH", "Nidra Jute Cushion Covers", "Nidra", 799, 320, "SUP-06", False, False, None),
        ("dinnerware", "DNR", "Firoza Stoneware Dinner Set 18 pc", "Firoza", 3999, 1850, "SUP-07", False, False, None),
        ("dinnerware", "DNR", "Firoza Melamine Dinner Set", "Firoza", 1899, 820, "SUP-07", False, False, None),
        ("storage", "STR", "Tavaa Bamboo Storage Basket", "Tavaa", 699, 280, "SUP-06", False, False, None),
        ("storage", "STR", "Tavaa Modular Drawer Organiser", "Tavaa", 1299, 560, "SUP-06", False, False, None),
    ],
    "personal_care": [
        ("shampoo", "SHP", "Veda Argan Repair Shampoo 300 ml", "Veda", 549, 210, "SUP-08", False, False, None),
        ("shampoo", "SHP", "Veda Anti-dandruff Shampoo 340 ml", "Veda", 399, 150, "SUP-08", False, False, None),
        ("shampoo", "SHP", "Veda Onion Hair Shampoo 250 ml", "Veda", 449, 170, "SUP-08", False, False, None),
        ("perfume", "PRF", "Attar House Oud Noir Eau de Parfum 100 ml", "Attar House", 3999, 1700, "SUP-08", True, False, None),
        ("perfume", "PRF", "Attar House Citrus Bloom Eau de Toilette", "Attar House", 1999, 820, "SUP-08", False, False, None),
        ("perfume", "PRF", "Attar House Musk Attar 12 ml", "Attar House", 899, 360, "SUP-08", False, False, None),
        ("serum", "SRM", "Glowlab Vitamin C Face Serum 30 ml", "Glowlab", 899, 330, "SUP-08", False, False, "serum_opened"),
        ("serum", "SRM", "Glowlab Niacinamide 10% Serum", "Glowlab", 699, 260, "SUP-08", False, False, None),
        ("serum", "SRM", "Glowlab Hyaluronic Hydra Serum", "Glowlab", 799, 300, "SUP-08", False, False, None),
        ("toothbrush_heads", "TBH", "SonicClean Brush Heads Pack of 4", "SonicClean", 1299, 520, "SUP-08", False, False, None),
        ("toothbrush_heads", "TBH", "SonicClean Sensitive Brush Heads", "SonicClean", 1199, 480, "SUP-08", False, False, None),
        ("moisturiser", "MST", "Glowlab Ceramide Moisturiser", "Glowlab", 749, 280, "SUP-08", False, False, None),
        ("moisturiser", "MST", "Glowlab SPF 30 Day Cream", "Glowlab", 649, 240, "SUP-08", False, False, None),
        ("sunscreen", "SUN", "Glowlab Matte Sunscreen SPF 50", "Glowlab", 599, 220, "SUP-08", False, False, None),
        ("sunscreen", "SUN", "Glowlab Kids Mineral Sunscreen", "Glowlab", 699, 260, "SUP-08", False, False, "recall_sunscreen"),
        ("lipstick", "LIP", "Rang Matte Lipstick Ruby", "Rang", 699, 250, "SUP-08", False, False, None),
        ("lipstick", "LIP", "Rang Liquid Lipstick Nude", "Rang", 799, 290, "SUP-08", False, False, None),
        ("bodywash", "BDW", "Veda Sandalwood Body Wash", "Veda", 399, 150, "SUP-08", False, False, None),
        ("bodywash", "BDW", "Veda Charcoal Body Wash", "Veda", 349, 130, "SUP-08", False, False, None),
        ("beard_oil", "BRD", "Veda Beard Growth Oil", "Veda", 499, 180, "SUP-08", False, False, None),
    ],
}
CAT_PREFIX = {"apparel": "APP", "small_electronics": "ELE", "homeware": "HOM", "personal_care": "PCR"}
HYGIENE_SUBS = {"swimwear", "innerwear"}
ELECTRICAL_HOME = {"lamp", "kettle"}

FIRST = ["Aarav", "Vivaan", "Aditya", "Arjun", "Sai", "Reyansh", "Krishna", "Ishaan", "Rohan", "Kabir", "Ananya", "Diya", "Saanvi",
         "Aadhya", "Kavya", "Priya", "Meera", "Isha", "Nisha", "Pooja", "Lakshmi", "Divya", "Harini", "Rahul", "Vikram", "Karthik",
         "Siddharth", "Neha", "Sneha", "Tanvi", "Farhan", "Zoya", "Gurpreet", "Simran", "Arnav", "Riya", "Manish", "Deepa", "Suresh", "Anjali"]
LAST = ["Sharma", "Verma", "Iyer", "Nair", "Reddy", "Patel", "Shah", "Gupta", "Mehta", "Menon", "Rao", "Das", "Banerjee", "Chatterjee",
        "Kulkarni", "Joshi", "Singh", "Kaur", "Khan", "Pillai", "Krishnan", "Mukherjee", "Desai", "Bhat", "Agarwal", "Malhotra"]
APPROVERS = {
    "returns_assessor": ["Kavitha Raman (Assessor)", "Imran Sheikh (Assessor)"],
    "product_safety": ["Dr. Meenakshi Iyer (Product Safety)", "Rakesh Nair (Quality)"],
    "merchandising": ["Ritu Kapoor (Merchandising)", "Anand Bose (Merchandising)"],
    "returns_operations": ["Sunil Menon (Returns Ops)", "Farah Qureshi (Returns Ops)"],
    "customer_service": ["Neha Joshi (Customer Service)"],
}

RECALLS = [
    ("RCL-2026-001", "recall_powerbank", "VC20K-B2611", "Cell overheating risk in batch B2611"),
    ("RCL-2026-002", "recall_kettle", "TGK-0926", "Lid hinge may detach when hot"),
    ("RCL-2026-003", "recall_sunscreen", "GLS-KMS-118", "Microbial contamination in batch 118"),
]


def describe(sub, name, cat, price, premium, hygiene):
    base = {"apparel": "garment", "small_electronics": "device", "homeware": "home product", "personal_care": "personal care product"}[cat]
    extra = []
    if premium:
        extra.append("premium range")
    if hygiene:
        extra.append("hygiene-sensitive: resale only with seal or liner intact")
    if cat == "small_electronics":
        extra.append("functional and electrical test required before resale of opened units")
    if sub in ELECTRICAL_HOME:
        extra.append("electrical homeware")
    return f"{name}. {sub.replace('_', ' ').capitalize()} {base} priced at INR {price:,}" + (f"; {', '.join(extra)}." if extra else ".")


def build_reference():
    executemany("INSERT INTO stores VALUES (%s,%s,%s,%s,%s)", STORES)
    executemany("INSERT INTO suppliers VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", SUPPLIERS)
    cities = [s[2] for s in STORES[:10]]
    tiers = ["Blue"] * 5 + ["Silver"] * 3 + ["Gold"] * 2 + ["Platinum"]
    customers = []
    for i in range(1, 121):
        fn, ln = RNG.choice(FIRST), RNG.choice(LAST)
        customers.append((f"CUS-{i:05d}", f"{fn} {ln}", f"{fn.lower()}.{ln.lower()}{i}@example.in",
                          f"+91 9{RNG.randint(100000000, 999999999)}", RNG.choice(cities), RNG.choice(tiers),
                          (NOW - timedelta(days=RNG.randint(200, 2200))).date()))
    executemany("INSERT INTO customers VALUES (%s,%s,%s,%s,%s,%s,%s)", customers)

    products, keys = [], {}
    for cat, items in CATALOG.items():
        for idx, (sub, code, name, brand, price, cost, sup, premium, battery, key) in enumerate(items):
            sku = f"{CAT_PREFIX[cat]}-{code}-{101 + idx * 7:04d}"
            hygiene = sub in HYGIENE_SUBS or cat == "personal_care"
            functional = cat == "small_electronics" or sub in ELECTRICAL_HOME
            warranty = 12 if functional else 0
            products.append((sku, name, cat, sub, brand, price, cost, sup, premium, hygiene, functional, battery, warranty,
                             describe(sub, name, cat, price, premium, hygiene)))
            if key:
                keys[key] = sku
    executemany("INSERT INTO products (sku, name, category, subcategory, brand, price, unit_cost, supplier_id, is_premium, hygiene_sensitive, "
                "requires_functional_test, has_battery, warranty_months, description) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", products)
    meta_set("scenario_skus", keys)
    executemany("INSERT INTO recalls VALUES (%s,%s,%s,%s,%s,true)",
                [(rid, keys[k], batch, (NOW - timedelta(days=20 + i * 15)).date(), reason) for i, (rid, k, batch, reason) in enumerate(RECALLS)])
    return [c[0] for c in customers], products, keys


def build_orders(customer_ids, products, keys):
    store_ids = [s[0] for s in STORES[:10]]
    skus = [(p[0], p[5]) for p in products]
    recall_skus = {keys[k] for k in ("recall_powerbank", "recall_kettle", "recall_sunscreen")}
    orders, lines = [], []
    for i in range(900):
        oid = f"ORD-2026-{4001 + i:06d}"
        ecom = RNG.random() < 0.4
        dt = NOW - timedelta(days=RNG.uniform(1, 180), hours=RNG.uniform(0, 10))
        n = RNG.choices([1, 2, 3], [55, 35, 10])[0]
        total = 0
        for k in range(n):
            sku, price = RNG.choice(skus)
            if sku in recall_skus and RNG.random() < 0.7:
                sku, price = RNG.choice(skus)
            qty = 1 if RNG.random() < 0.9 else 2
            lines.append((f"OL-{4001 + i:06d}-{k + 1}", oid, sku, qty, price, True))
            total += qty * price
        orders.append((oid, RNG.choice(customer_ids), "ECOM" if ecom else RNG.choice(store_ids), "ecommerce" if ecom else "store",
                       dt, total, RNG.choices(["UPI", "Card", "Cash", "Wallet"], [45, 30, 15, 10])[0]))
    # Reserved recent orders for the 7 demo scenarios (5 lines each, unreturned).
    scenario_lines = {}
    n = 900
    for s in SCENARIOS:
        sku = keys[s["product_key"]]
        price = next(p[5] for p in products if p[0] == sku)
        scenario_lines[s["id"]] = []
        for j in range(5):
            oid = f"ORD-2026-{4001 + n:06d}"
            ecom = s["id"] in ("SCN-ELE-FT", "SCN-PC-OPN") and j % 2 == 0
            orders.append((oid, RNG.choice(customer_ids), "ECOM" if ecom else RNG.choice(store_ids[:6]), "ecommerce" if ecom else "store",
                           NOW - timedelta(days=4 + j, hours=3), price, RNG.choice(["UPI", "Card"])))
            lid = f"OL-{4001 + n:06d}-1"
            lines.append((lid, oid, sku, 1, price, True))
            scenario_lines[s["id"]].append(lid)
            n += 1
    executemany("INSERT INTO orders VALUES (%s,%s,%s,%s,%s,%s,%s)", orders)
    executemany("INSERT INTO order_lines VALUES (%s,%s,%s,%s,%s,%s)", lines)
    meta_set("scenario_lines", scenario_lines)


def build_embeddings():
    pols = [(pid, cat, title, text) for pid, cat, title, text in POLICIES]
    vecs, space = llm.embed([f"{t}. {x}" for _, _, t, x in pols])
    executemany("INSERT INTO policies VALUES (%s,%s,%s,%s,%s,%s,%s::vector)",
                [(pid, cat, title, text, POLICY_VERSION, datetime(2026, 10, 1).date(), vec(v)) for (pid, cat, title, text), v in zip(pols, vecs)])
    prods = q("SELECT sku, name, description FROM products ORDER BY sku")
    pv, _ = llm.embed([p["description"] for p in prods], prefer="hashed" if space == "hashed" else None)
    executemany("UPDATE products SET embedding=%s::vector WHERE sku=%s", [(vec(v), p["sku"]) for p, v in zip(prods, pv)])
    meta_set("embedding_space", space)


# ------------------------------------------------------------------ historical returns

def synth_intake(p: dict) -> dict:
    """Plausible intake for a historical return of product p."""
    cat, sub = p["category"], p["subcategory"]
    roll = RNG.random()
    photos = [{"label": "Front view", "url": f"/api/media/evidence/syn-{p['sku']}-front.svg", "findings": []}]
    if cat == "apparel":
        reason = RNG.choices(["size_mismatch", "colour_mismatch", "change_of_mind", "defective", "quality_issue", "not_as_described"], [40, 12, 15, 13, 10, 10])[0]
        ck = {"tags_attached": True, "worn_signs": "none", "stains": False, "odour": False, "damage": "none"}
        if sub in HYGIENE_SUBS:
            ck["hygiene_liner_intact"] = roll > 0.35
        if roll < 0.15:
            ck.update(tags_attached=False, worn_signs="light")
            photos[0]["findings"] = ["Tags removed", "Light wear"]
        elif roll < 0.25 or reason == "defective":
            ck.update(damage="repairable")
            photos.append({"label": "Defect close-up", "url": f"/api/media/evidence/syn-{p['sku']}-zipper.svg",
                           "findings": [RNG.choice(["Zipper pull broken", "Loose button", "Open seam at side"])]})
        elif roll < 0.32:
            ck.update(stains=True, worn_signs="light")
            photos.append({"label": "Stain close-up", "url": f"/api/media/evidence/syn-{p['sku']}-stain.svg", "findings": ["Stain on front"]})
        else:
            photos[0]["findings"] = ["No visible wear"]
    elif cat == "small_electronics":
        reason = RNG.choices(["change_of_mind", "wrong_item", "defective", "damaged_in_transit", "missing_parts"], [30, 20, 30, 10, 10])[0]
        sealed = reason in ("change_of_mind", "wrong_item") and roll < 0.55
        ck = {"seal_intact": sealed, "powers_on": "not_tested" if sealed else RNG.choice(["yes", "no", "not_tested"]),
              "physical_damage": "none" if roll < 0.85 else RNG.choice(["minor", "major"]),
              "accessories_complete": reason != "missing_parts", "serial_matches": True, "battery_swelling": roll > 0.97}
        photos[0]["findings"] = ["Factory seal intact"] if sealed else ["Box opened"]
    elif cat == "homeware":
        reason = RNG.choices(["colour_mismatch", "change_of_mind", "damaged_in_transit", "missing_parts", "defective"], [25, 25, 25, 15, 10])[0]
        dmg = "none" if reason in ("colour_mismatch", "change_of_mind") else RNG.choice(["none", "chip", "crack", "broken"]) if reason == "damaged_in_transit" else "none"
        ck = {"unused": reason in ("colour_mismatch", "change_of_mind", "missing_parts"), "packaging_intact": roll < 0.7, "damage": dmg,
              "components_complete": reason != "missing_parts", "sharp_edges": dmg in ("crack", "broken") and sub == "glassware", "stains": False}
        if dmg != "none":
            photos.append({"label": "Damage close-up", "url": f"/api/media/evidence/syn-{p['sku']}-damage.svg", "findings": [f"{dmg.capitalize()} visible"]})
    else:
        reason = RNG.choices(["change_of_mind", "wrong_item", "skin_reaction", "damaged_in_transit"], [50, 20, 15, 15])[0]
        opened = reason == "skin_reaction" or roll < 0.45
        ck = {"seal_intact": not opened, "product_used": opened and roll < 0.35, "batch_code_visible": True, "expiry_ok": True,
              "packaging_damaged": reason == "damaged_in_transit", "contamination_signs": False}
        photos[0]["findings"] = ["Seal broken"] if opened else ["Seal intact"]
    if RNG.random() < 0.08:  # incomplete intake evidence
        ck.pop(next(iter(ck)))
    return {"reason_code": reason, "reason_text": reason.replace("_", " ").capitalize(), "checklist": ck, "photos": photos,
            "notes": "", "declarations": {}}


def simulate_humans(case_id: str):
    order = {"HC-SAFETY": 0, "HC-CONDITION": 1, "HC-DISPUTE": 2, "HC-DISPOSITION": 3}
    for _ in range(6):
        tasks = sorted(q("SELECT * FROM human_tasks WHERE return_id=%s AND status='open'", (case_id,)), key=lambda t: order[t["checkpoint"]])
        if not tasks:
            return
        t = tasks[0]
        r = q1("SELECT * FROM returns WHERE id=%s", (case_id,))
        body = {"decision": "approve", "approver": RNG.choice(APPROVERS[t["role"]]), "role": t["role"], "reason": "Checked against evidence."}
        if t["checkpoint"] == "HC-SAFETY":
            passed = RNG.random() < 0.85
            body["test_result"] = {"passed": passed, "notes": "Functional / hygiene check " + ("passed" if passed else "failed")}
            body["reason"] = body["test_result"]["notes"]
        elif t["checkpoint"] == "HC-CONDITION" and RNG.random() < 0.25 and r["grade"] in ("A", "B", "C"):
            body.update(decision="amend", grade=chr(ord(r["grade"]) + 1), reason="Assessor graded more conservatively after handling the item.")
        elif t["checkpoint"] == "HC-DISPOSITION":
            alts = q("SELECT route FROM route_valuations WHERE return_id=%s AND eligible AND route<>%s ORDER BY rank", (case_id, r["proposed_route"]))
            if alts and RNG.random() < 0.14:
                body.update(decision="amend", route=alts[0]["route"], reason="Merchandising preference: stock position and season.")
            else:
                body["route"] = r["proposed_route"]
        decide(t["id"], body, force_fallback=True)


def backdate(case_id: str, t0: datetime, cycle_h: float):
    shift = NOW - t0
    done = t0 + timedelta(hours=cycle_h)
    execute("UPDATE returns SET created_at=%s, updated_at=%s, decided_at=CASE WHEN status='completed' THEN %s END WHERE id=%s", (t0, done, done, case_id))
    for table, col in (("agent_runs", "started_at"), ("evidence", "created_at"), ("messages", "created_at"), ("audit_events", "ts")):
        execute(f"UPDATE {table} SET {col}={col} - %s WHERE return_id=%s", (shift, case_id))
    execute("UPDATE human_tasks SET created_at=created_at - %s, due_at=due_at - %s WHERE return_id=%s AND status='done'", (shift, shift, case_id))
    execute("UPDATE approvals SET created_at=%s WHERE return_id=%s", (done, case_id))


def build_history(n=140):
    lines = q("""SELECT l.id, l.order_id, o.order_date, o.channel, o.store_id, p.* FROM order_lines l JOIN orders o ON o.id=l.order_id
                 JOIN products p ON p.sku=l.sku WHERE o.order_date < now() - interval '3 days' AND o.order_date > now() - interval '100 days'
                 ORDER BY l.id""")
    lines = [ln for ln in lines if int(ln["order_id"][-6:]) < 4901]
    picks = RNG.sample(lines, n)
    picks.sort(key=lambda x: x["order_date"])
    for i, ln in enumerate(picks):
        intake = synth_intake(ln)
        t0 = min(ln["order_date"] + timedelta(days=RNG.uniform(1, 14)), NOW - timedelta(hours=6))
        body = {"order_id": ln["order_id"], "line_id": ln["id"], "channel": ln["channel"],
                "store_id": ln["store_id"] if ln["channel"] == "store" or RNG.random() < 0.5 else "RC-CHN", **intake}
        if RNG.random() < 0.03:
            body["declarations"] = {"disputed": True}
        cid = create_return(body, is_seed=True, created_at=t0)
        drain(run_workflow(cid, delay=0, force_fallback=True))
        st = q1("SELECT status FROM returns WHERE id=%s", (cid,))["status"]
        recent = i >= n - 9
        if st == "awaiting_evidence" and not recent:
            r = q1("SELECT checklist, sku FROM returns WHERE id=%s", (cid,))
            from .actions import add_evidence  # noqa: PLC0415
            full = synth_intake(ln)["checklist"]
            add_evidence(cid, {"kind": "checklist", "label": "Completed checklist", "data": {**full, **r["checklist"]}}, created_by="store_associate")
            drain(run_workflow(cid, delay=0, force_fallback=True))
        if not recent:
            if RNG.random() < 0.02:
                dispute(cid, "Customer disagrees with condition grade")
            simulate_humans(cid)
        backdate(cid, t0, RNG.uniform(3, 52) if not recent else 0.2)


def main():
    t = time.time()
    if pool.closed:
        pool.open()
    with pool.connection() as conn:
        conn.execute((Path(__file__).parent / "schema.sql").read_text())
    customer_ids, products, keys = build_reference()
    build_orders(customer_ids, products, keys)
    build_embeddings()
    build_history()
    execute("UPDATE returns SET is_seed=true")
    counts = {t_: q1(f"SELECT count(*)::int AS n FROM {t_}")["n"] for t_ in ("stores", "customers", "suppliers", "products", "orders", "order_lines", "returns", "policies", "agent_runs", "approvals", "human_tasks")}
    print("seeded", counts, f"in {time.time() - t:.1f}s")


if __name__ == "__main__":
    main()
