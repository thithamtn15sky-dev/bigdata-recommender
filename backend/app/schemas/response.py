from __future__ import annotations

from pydantic import BaseModel


class Overview(BaseModel):
    total_ratings: int
    total_users: int
    total_items: int
    average_rating: float
    sparsity: float
    date_min: str
    date_max: str
    source: str


class RatingBucket(BaseModel):
    rating: int
    count: int
    pct: float


class UserSummary(BaseModel):
    user_id: str
    n_ratings: int
    avg_rating: float


class UserPage(BaseModel):
    total: int
    page: int
    limit: int
    items: list[UserSummary]


class Product(BaseModel):
    item_id: str
    has_metadata: bool
    title: str | None
    brand: str | None
    price: str | None
    image_url: str | None
    main_category: str | None
    category: str | None
    categories: list[str]


class HistoryItem(Product):
    rating: float
    timestamp: int
    date: str
    split: str


class UserProfile(BaseModel):
    user_id: str
    n_ratings: int
    avg_rating: float
    first_date: str
    last_date: str
    n_five_star: int
    n_train: int | None
    n_test: int | None


class UserHistory(BaseModel):
    user: UserProfile
    total: int
    returned: int
    items: list[HistoryItem]


class Recommendation(Product):
    rank: int
    score: float
    in_test_set: bool


class UserRecommendations(BaseModel):
    user_id: str
    k: int
    model: str
    score_meaning: str
    excluded_train_items: int
    hits_in_test_set: int
    n_test_items: int
    recommendations: list[Recommendation]
