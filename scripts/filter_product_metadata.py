#!/usr/bin/env python3

import csv
import gzip
import html
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
META_CANDIDATES = [
    os.path.join(ROOT, "data/raw/meta_Cell_Phones_and_Accessories.json"),
    os.path.join(ROOT, "data/raw/meta_Cell_Phones_and_Accessories.json.gz"),
]
RATINGS_CSV = os.path.join(ROOT, "data/processed/Cell_Phones_5core.csv")
OUT_CSV = os.path.join(ROOT, "data/processed/product_metadata.csv")
OUT_STATS = os.path.join(ROOT, "results/metadata_stats.json")

FIELDS = ["asin", "title", "brand", "main_cat", "category", "price", "image_url"]


def find_meta_file():
    for path in META_CANDIDATES:
        if os.path.exists(path):
            return path
    sys.exit("Không tìm thấy file metadata:\n  " + "\n  ".join(META_CANDIDATES))


def open_text(path):
    if path.endswith(".gz"):
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, "r", encoding="utf-8")


def load_item_ids():
    with open(RATINGS_CSV, newline="", encoding="utf-8") as f:
        return {row["item_id"] for row in csv.DictReader(f)}


def clean_text(value):
    if not isinstance(value, str):
        return ""
    return " ".join(html.unescape(value).split())


def to_row(rec):
    images = rec.get("imageURLHighRes") or rec.get("imageURL") or []
    price = clean_text(rec.get("price"))
    category = rec.get("category") or []
    return {
        "asin": rec["asin"],
        "title": clean_text(rec.get("title")),
        "brand": clean_text(rec.get("brand")),
        "main_cat": clean_text(rec.get("main_cat")),
        "category": " > ".join(clean_text(c) for c in category if isinstance(c, str)),
        "price": price if price.startswith("$") else "",
        "image_url": images[0] if images else "",
    }


def main():
    t0 = time.time()
    meta_path = find_meta_file()
    item_ids = load_item_ids()
    print(f"5-core: {len(item_ids):,} sản phẩm", flush=True)

    kept = {}
    stats = {"meta_lines": 0, "meta_bad_lines": 0, "meta_matched_lines": 0,
             "duplicate_asin_lines": 0}

    with open_text(meta_path) as f:
        for line in f:
            stats["meta_lines"] += 1
            if stats["meta_lines"] % 100_000 == 0:
                print(f"  đã đọc {stats['meta_lines']:,} dòng, "
                      f"khớp {len(kept):,}", flush=True)
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                stats["meta_bad_lines"] += 1
                continue
            asin = rec.get("asin")
            if asin not in item_ids:
                continue
            stats["meta_matched_lines"] += 1
            row = to_row(rec)
            if asin in kept:
                stats["duplicate_asin_lines"] += 1
                if not kept[asin]["title"] and row["title"]:
                    kept[asin] = row
                continue
            kept[asin] = row

    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for asin in sorted(kept):
            writer.writerow(kept[asin])

    rows = kept.values()
    stats.update({
        "items_5core": len(item_ids),
        "items_with_metadata": len(kept),
        "items_without_metadata": len(item_ids) - len(kept),
        "coverage": round(len(kept) / len(item_ids), 4),
        "with_title": sum(1 for r in rows if r["title"]),
        "with_brand": sum(1 for r in rows if r["brand"]),
        "with_price": sum(1 for r in rows if r["price"]),
        "with_image": sum(1 for r in rows if r["image_url"]),
        "seconds": round(time.time() - t0, 1),
    })
    os.makedirs(os.path.dirname(OUT_STATS), exist_ok=True)
    with open(OUT_STATS, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)

    print(json.dumps(stats, indent=2, ensure_ascii=False))
    print(f"Đã ghi {OUT_CSV}")


if __name__ == "__main__":
    main()
