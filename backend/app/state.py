from __future__ import annotations

from dataclasses import dataclass

from app.services.catalog_service import CatalogService
from app.services.dataset_service import DatasetService
from app.services.mahout_service import MahoutService
from app.services.model_service import ModelService
from app.services.product_service import ProductService
from app.services.recommendation_service import RecommendationService


@dataclass
class Services:
    dataset: DatasetService
    models: ModelService
    products: ProductService
    recommender: RecommendationService
    mahout: MahoutService
    catalog: CatalogService


_services: Services | None = None


def load() -> Services:
    global _services
    dataset = DatasetService()
    products = ProductService()
    _services = Services(
        dataset=dataset,
        models=ModelService(),
        products=products,
        recommender=RecommendationService(),
        mahout=MahoutService(),
        catalog=CatalogService(dataset, products),
    )
    return _services


def get() -> Services:
    if _services is None:
        raise RuntimeError("Services chưa được khởi tạo")
    return _services
