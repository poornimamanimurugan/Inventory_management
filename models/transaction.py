"""Value object for a single line item inside a sale or purchase."""

from dataclasses import dataclass


@dataclass
class TransactionItem:
    """One product line: which product, how many, and at what price."""

    product_id: int
    quantity: int
    unit_price: float
