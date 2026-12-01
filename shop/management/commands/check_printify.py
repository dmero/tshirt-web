import os

import requests
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "List connected Printify shops, products, and enabled variants."

    def handle(self, *args, **options):
        token = os.environ.get("PRINTIFY_API_TOKEN")
        if not token:
            raise CommandError("Set PRINTIFY_API_TOKEN on this web service.")

        with requests.Session() as session:
            session.headers.update({
                "Authorization": f"Bearer {token}",
                "User-Agent": "T-Shirt-Shop/1.0",
            })
            shops = self.fetch(session, "shops.json")
            if not shops:
                self.stdout.write("Connected. No shops found in this Printify account.")
            for shop in shops:
                self.stdout.write(f"Shop {shop['id']}: {shop['title']}")
                page = 1
                while True:
                    products = self.fetch(session, f"shops/{shop['id']}/products.json?page={page}")
                    if not products["data"] and page == 1:
                        self.stdout.write("  No products in this shop.")
                    for product in products["data"]:
                        self.stdout.write(f"  Product {product['id']}: {product['title']}")
                        for variant in product["variants"]:
                            if variant["is_enabled"]:
                                self.stdout.write(f"    {variant['id']}: {variant['title']}")
                    if page >= products["last_page"]:
                        break
                    page += 1

    def fetch(self, session, path):
        try:
            response = session.get(f"https://api.printify.com/v1/{path}", timeout=15)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            raise CommandError(f"Printify returned HTTP {exc.response.status_code}. Check the token and read permissions.") from None
        except (requests.RequestException, ValueError):
            raise CommandError("Could not read a response from Printify. Try again shortly.") from None
