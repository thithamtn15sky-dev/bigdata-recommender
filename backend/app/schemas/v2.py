from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel


class ProductCard(BaseModel):
    item_id: str
    has_metadata: bool
    title: str | None
    brand: str | None
    price: str | None
    image_url: str | None
    main_category: str | None
    category: str | None
    categories: list[str]
    n_ratings: int
    avg_rating: float | None


class RelatedProduct(ProductCard):
    llr: float


class RatingCount(BaseModel):
    rating: int
    count: int


class ProductDetail(ProductCard):
    rating_distribution: list[RatingCount]
    related: list[RelatedProduct]
    related_source: str


class ProductPage(BaseModel):
    total: int
    page: int
    limit: int
    items: list[ProductCard]


class BrandCount(BaseModel):
    brand: str
    count: int


class CategoryCount(BaseModel):
    category: str
    count: int


class UserSummary(BaseModel):
    user_id: str
    n_ratings: int
    avg_rating: float


class UserPage(BaseModel):
    total: int
    page: int
    limit: int
    items: list[UserSummary]


class UserDetail(BaseModel):
    user_id: str
    n_ratings: int
    avg_rating: float
    first_date: str
    last_date: str
    n_train: int
    n_test: int
    rating_distribution: list[RatingCount]


class HistoryItem(ProductCard):
    rating: float
    timestamp: int
    date: str
    split: Literal["train", "test"]


class UserHistory(BaseModel):
    user_id: str
    split: Literal["all", "train", "test"]
    total: int
    returned: int
    items: list[HistoryItem]


class Because(BaseModel):
    item_id: str
    title: str | None
    llr: float


class RecommendationItem(ProductCard):
    rank: int
    score: float
    in_test_set: bool
    because: list[Because]


class Recommendations(BaseModel):
    user_id: str
    k: int
    source: Literal["cco_llr", "popularity_fallback"]
    history_size: int
    excluded_items: int
    score_note: str
    latency_ms: float
    items: list[RecommendationItem]


class Overview(BaseModel):
    users: int
    products: int
    ratings: int
    products_with_metadata: int
    average_rating: float
    date_min: str
    date_max: str
    recommendation_coverage: dict[str, Any]
    model: dict[str, Any]
    service: dict[str, Any]
