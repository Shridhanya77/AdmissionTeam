from rest_framework.permissions import BasePermission


def is_super_admin(user):
    return bool(
        user
        and user.is_authenticated
        and (
            getattr(user, "is_superuser", False)
            or getattr(user, "role", None) == "SUPER_ADMIN"
        )
    )


class IsSuperAdmin(BasePermission):
    message = "This action requires Super Admin privileges."

    def has_permission(self, request, view):
        return is_super_admin(request.user)
