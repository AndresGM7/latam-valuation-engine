"""Market sizing, population, and CANVAS segment data."""
from .demographics import (
    CITIES_2024,
    COUNTRIES_2025,
    CityDemographics,
    CountryCode,
    CountryDemographics,
    MarketSizing,
    compute_market_size,
    get_city,
    get_country,
    list_cities,
)

__all__ = [
    "CountryCode", "CountryDemographics", "CityDemographics", "MarketSizing",
    "compute_market_size", "get_country", "get_city", "list_cities",
    "COUNTRIES_2025", "CITIES_2024",
]
