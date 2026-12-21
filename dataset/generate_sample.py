import csv
import random
from datetime import date, timedelta
from pathlib import Path

# Rebuild with: python dataset/generate_sample.py
random.seed(481516)
root = Path(__file__).resolve().parent
out = root / "insightiq_sample.csv"
base = date(2023, 1, 1)
regions = ["North", "South", "East", "West"]
channels = ["Online", "Retail", "Partner"]
products = ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"]
header = [
    "record_id",
    "customer_id",
    "order_date",
    "region",
    "region",
    "channel",
    "product",
    "quantity",
    "unit_price",
    "revenue",
    "discount_rate",
    "customer_note",
    "constant_source",
    "status",
]
rows = []
for i in range(1, 33001):
    region = random.choice(regions)
    if i % 311 == 0:
        region = {"North": " north ", "South": "SOUTH", "East": "East ", "West": "west"}[region]
    region_copy = region
    if i % 401 == 0:
        region_copy = region.lower()
    channel = random.choice(channels)
    if i % 503 == 0:
        channel = "On-line"
    day = base + timedelta(days=random.randrange(0, 1095))
    order_date = day.isoformat()
    if i % 19 == 0:
        order_date = "not-a-date"
    quantity = str(random.randint(1, 20))
    if i % 13 == 0:
        quantity = "many"
    price = round(random.uniform(3.5, 240.0), 2)
    revenue = round(int(quantity) * price, 2) if quantity.isdigit() else "unknown"
    if i % 997 == 0:
        revenue = "999999.99"
    campaign = random.choice(
        ["standard fulfillment", "regional campaign", "repeat customer", "seasonal promotion"]
    )
    note = f"Synthetic order {i:05d} for {campaign} "
    note += f"with reference {random.randrange(100000, 999999)}"
    values = [
        f"ORD-{i:07d}",
        f"CUST-{random.randrange(1, 25001):06d}",
        order_date,
        region,
        region_copy,
        channel,
        random.choice(products),
        quantity,
        f"{price:.2f}",
        f"{revenue:.2f}" if isinstance(revenue, float) else revenue,
        f"{9.99:.2f}" if i % 997 == 0 else f"{random.uniform(0.05, 0.25):.3f}",
        note,
        "constant",
        random.choice(["complete", "pending", "returned"]),
    ]
    if i % 17 == 0:
        values[1] = ""
    if i % 29 == 0:
        values[9] = ""
    if i % 43 == 0:
        values[3] = ""
    if i % 59 == 0:
        values[10] = ""
    if i % 101 == 0:
        values[2] = ""
    rows.append(values)

# Exact repeated full records are intentionally included at a predictable interval.
for index in range(0, 33000, 173):
    rows.append(rows[index].copy())

with out.open("w", encoding="utf-8", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(header)
    writer.writerows(rows)
print(f"{out}\nrows={len(rows)} including header={len(rows) + 1}\nbytes={out.stat().st_size}")
