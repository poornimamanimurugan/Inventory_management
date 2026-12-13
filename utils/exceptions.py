"""Custom exception types for errors the application expects and handles."""


class InventoryError(Exception):
    """Base class for expected application errors."""


class ValidationError(InventoryError):
    """Raised when user input fails a business rule (bad value, duplicate, ...)."""


class AuthenticationError(InventoryError):
    """Raised when a login attempt fails."""


class AuthorizationError(InventoryError):
    """Raised when a user lacks permission for an action."""


class NotFoundError(InventoryError):
    """Raised when a requested record does not exist."""


class InsufficientStockError(InventoryError):
    """Raised when a sale would take stock below zero."""
