"""Seed the two selected designs from the shop owner's Printify catalog."""
import os
from decimal import Decimal
from html import unescape

import requests
from django.db import migrations
from django.utils.html import strip_tags
from django.utils.text import slugify


SHOP_ID = "22320358"
DESIGNS = (
    ("6b0e3e4f7d7e816e11037d07", "gothic-woman-classic-car-vintage-lowrider"),
    ("6b0e3c98d3674341e90e9962", "gothic-woman-classic-car-alternative-art"),
)
SIZE_ORDER = ("XS", "S", "M", "L", "XL", "2XL", "3XL", "4XL", "5XL")


def import_designs(apps, schema_editor):
    token = os.environ.get("PRINTIFY_API_TOKEN")
    if not token:
        if os.environ.get("RENDER"):
            raise RuntimeError("Set PRINTIFY_API_TOKEN before deploying the Printify catalog.")
        return

    Product = apps.get_model("shop", "Product")
    Category = apps.get_model("shop", "Category")
    category, _ = Category.objects.get_or_create(name="Graphic Tees", defaults={"slug": slugify("Graphic Tees")})
    with requests.Session() as session:
        session.headers.update({"Authorization": f"Bearer {token}", "User-Agent": "T-Shirt-Shop/1.0"})
        for product_id, slug in DESIGNS:
            url = f"https://api.printify.com/v1/shops/{SHOP_ID}/products/{product_id}.json"
            response = session.get(url, timeout=20)
            response.raise_for_status()
            data = response.json()
            options = {}
            for option in data["options"]:
                for value in option["values"]:
                    options[value["id"]] = (option["type"], value["title"])
            variants = {}
            prices = []
            for variant in data["variants"]:
                if not variant["is_enabled"] or not variant.get("is_available", True):
                    continue
                choice = dict(options[key] for key in variant["options"])
                price = Decimal(variant["price"]) / 100
                if price <= 0:
                    raise ValueError(f"Set a retail price for variant {variant['id']}")
                prices.append(price)
                variants.setdefault(choice["size"], {})[choice["color"]] = {
                    "id": variant["id"], "price": format(price, ".2f")
                }
            if not prices:
                raise ValueError(f"No available variants for {product_id}")
            images = data["images"]
            image = next((img for img in images if img.get("is_default")), images[0])
            sizes = sorted(variants, key=lambda s: SIZE_ORDER.index(s) if s in SIZE_ORDER else len(SIZE_ORDER))
            Product.objects.update_or_create(printify_id=product_id, defaults={
                "name": data["title"], "slug": slug, "description": unescape(strip_tags(data["description"])),
                "price": min(prices), "category": category, "mockup_url": image["src"],
                "variants": variants, "available_sizes": ",".join(sizes), "active": True,
            })


class Migration(migrations.Migration):
    dependencies = [("shop", "0006_printify_catalog")]
    operations = [migrations.RunPython(import_designs, migrations.RunPython.noop)]
