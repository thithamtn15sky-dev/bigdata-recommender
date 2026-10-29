from __future__ import annotations

from collections import Counter

import pandas as pd

from app.services.dataset_service import DatasetService
from app.services.product_service import ProductService


class CatalogService:
    def __init__(self, dataset: DatasetService, products: ProductService) -> None:
        self.products = products
        r = dataset.ratings
        stats = r.groupby("item_id")["rating"].agg(["size", "mean"])
        dist = pd.crosstab(r["item_id"], r["rating"].astype(int))
        self.n_ratings = stats["size"].astype(int).to_dict()
        self.avg = stats["mean"].astype(float).round(4).to_dict()
        self.dist = {item: {int(k): int(v) for k, v in row.items()} for item, row in dist.iterrows()}

        rows = []
        for item, n in sorted(self.n_ratings.items(), key=lambda kv: (-kv[1], kv[0])):
            meta = products.products.get(item, {})
            text = f"{item} {meta.get('title') or ''}".lower()
            rows.append((item, text, meta.get("brand"), bool(meta.get("image_url")),
                         frozenset(meta.get("categories") or ())))
        self.index = rows
        self.brands = Counter(b for _, _, b, _, _ in rows if b)
        self.categories = Counter(c for *_, cats in rows for c in cats if c != "Cell Phones & Accessories")

    def card(self, item_id: str) -> dict:
        meta = self.products.lookup(item_id)
        return {**meta, "n_ratings": self.n_ratings.get(item_id, 0), "avg_rating": self.avg.get(item_id)}

    def search(self, search: str | None, brand: str | None, has_image: bool | None,
               page: int, limit: int, category: str | None = None) -> dict:
        q = (search or "").strip().lower()
        terms = q.split()
        hits = [item for item, text, b, img, cats in self.index
                if all(t in text for t in terms)
                and (brand is None or b == brand)
                and (has_image is None or img == has_image)
                and (category is None or category in cats)]
        chunk = hits[(page - 1) * limit: page * limit]
        return {"total": len(hits), "page": page, "limit": limit, "items": [self.card(i) for i in chunk]}

    def top_brands(self, limit: int) -> list[dict]:
        return [{"brand": b, "count": c} for b, c in self.brands.most_common(limit)]

    def top_categories(self, limit: int) -> list[dict]:
        return [{"category": c, "count": n} for c, n in self.categories.most_common(limit)]

    def detail(self, item_id: str) -> dict | None:
        if item_id not in self.n_ratings:
            return None
        return {**self.card(item_id),
                "rating_distribution": [{"rating": k, "count": self.dist[item_id].get(k, 0)} for k in range(1, 6)]}

    def stats(self) -> dict:
        n = len(self.index)
        return {"products": n, "with_metadata": sum(1 for i, *_ in self.index if i in self.products.products),
                "with_image": sum(1 for _, _, _, img, _ in self.index if img), "brands": len(self.brands)}

