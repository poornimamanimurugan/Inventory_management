"""Tests for login and role-based access control."""

import pytest
from utils.exceptions import AuthenticationError, AuthorizationError


def test_login_success(app_environment):
    """Correct credentials return a User with the expected id and role."""
    auth, admin_id, _, _ = app_environment
    user = auth.login("testadmin", "securepass123")
    assert user.id == admin_id
    assert user.role == "admin"


def test_login_wrong_password(app_environment):
    """A wrong password raises AuthenticationError."""
    auth, _, _, _ = app_environment
    with pytest.raises(AuthenticationError):
        auth.login("testadmin", "wrong-password")


def test_staff_cannot_list_users(app_environment):
    """Staff accounts are blocked from admin-only user listing."""
    auth, _, staff_id, _ = app_environment
    staff = auth.login("teststaff", "securepass123")
    with pytest.raises(AuthorizationError):
        auth.list_users(staff)
