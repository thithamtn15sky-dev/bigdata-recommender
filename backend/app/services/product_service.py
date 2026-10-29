from __future__ import annotations

import csv

from app import config


class ProductService:
    def __init__(self) -> None:
        self.available = config.PRODUCT_METADATA_CSV.exists()
        self.products: dict[str, dict] = {}
        if not self.available:
            return
        with open(config.PRODUCT_METADATA_CSV, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                category = row.get("category") or ""
                self.products[row["asin"]] = {
                    "title": row.get("title") or None,
                    "brand": row.get("brand") or None,
                    "price": row.get("price") or None,
                    "image_url": row.get("image_url") or None,
                    "main_category": row.get("main_cat") or None,
                    "categories": [c.strip() for c in category.split(" > ") if c.strip()],
                }

    def lookup(self, item_id: str) -> dict:
        meta = self.products.get(item_id)
        if meta is None:
            return {"item_id": item_id, "has_metadata": False, "title": None, "brand": None,
                    "price": None, "image_url": None, "main_category": None,
                    "categories": [], "category": None}
        cats = meta["categories"]
        return {"item_id": item_id, "has_metadata": True, **meta,
                "category": cats[-1] if cats else meta["main_category"]}

    def info(self) -> dict:
        return {"available": self.available, "products_loaded": len(self.products),
                "file": "data/processed/product_metadata.csv"}
