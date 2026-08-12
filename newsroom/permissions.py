"""Role-based permission classes for the newsroom REST API.

Each class encodes a single access rule so API views remain declarative.
Combine them with DRF ``permission_classes`` on individual endpoints.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission

from .models import CustomUser


class CanReadArticles(BasePermission):
    """Allow authenticated reads; restrict writes to editors and journalists."""

    def has_permission(self, request, view):
        """Check whether the request method is allowed for the user role.

        Args:
            request: The incoming DRF request.
            view: The view being accessed.

        Returns:
            bool: True when the user may proceed.
        """
        if request.method in SAFE_METHODS:
            return request.user.is_authenticated
        return request.user.role in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]


class IsJournalistForCreate(BasePermission):
    """Restrict article creation to journalists."""

    def has_permission(self, request, view):
        """Allow POST only for journalists; other methods pass through.

        Args:
            request: The incoming DRF request.
            view: The view being accessed.

        Returns:
            bool: True when the user may proceed.
        """
        if request.method == "POST":
            return request.user.role == CustomUser.ROLE_JOURNALIST
        return True


class IsEditorForApprove(BasePermission):
    """Restrict article approval actions to authenticated editors."""

    def has_permission(self, request, view):
        """Require an authenticated editor for approval endpoints.

        Args:
            request: The incoming DRF request.
            view: The view being accessed.

        Returns:
            bool: True when the user is an authenticated editor.
        """
        return (
            request.user.is_authenticated
            and request.user.role == CustomUser.ROLE_EDITOR
        )


class IsReader(BasePermission):
    """Restrict subscription management to authenticated readers."""

    def has_permission(self, request, view):
        """Require an authenticated reader for subscription endpoints.

        Args:
            request: The incoming DRF request.
            view: The view being accessed.

        Returns:
            bool: True when the user is an authenticated reader.
        """
        return (
            request.user.is_authenticated
            and request.user.role == CustomUser.ROLE_READER
        )
