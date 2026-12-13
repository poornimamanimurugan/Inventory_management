"""Lightweight value object describing a product record."""

from dataclasses import dataclass


@dataclass
class Product:
    """Core product fields; full DB rows contain more columns than this."""

    id: int
    sku: str            # unique stock keeping unit code
    name: str
    unit_price: float   # selling price per unit
    quantity: int       # current stock on hand
    reorder_level: int  # stock level that triggers a low-stock alert
