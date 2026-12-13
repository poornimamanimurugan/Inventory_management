"""Lightweight value object describing a supplier/vendor."""

from dataclasses import dataclass


@dataclass
class Supplier:
    """Supplier contact details; optional fields default to None."""

    id: int
    name: str
    contact_person: str | None = None
    phone: str | None = None
    email: str | None = None
