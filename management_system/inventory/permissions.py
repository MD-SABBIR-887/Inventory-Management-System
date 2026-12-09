from rest_framework import permissions


class IsAdmin(permissions.BasePermission):
    """Only admins (role == 'admin' or superusers)."""
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_admin)


class IsUsers(permissions.BasePermission):
    """Any logged-in user with the 'user' or 'admin' role."""
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_admin or user.role == 'user'))
