from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from unfold.admin import ModelAdmin
from .models import User, ParentProfile, SchoolAdminProfile, StaffAdminProfile


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "role", "is_active", "is_staff", "date_joined")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")
    search_fields = ("username", "email", "phone")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Enterprise Role & Profile", {"fields": ("role", "phone")}),
        ("Audit", {"fields": ("created_at", "updated_at")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Role (IMPORTANT)", {"fields": ("role", "phone")}),
    )
    readonly_fields = (
        "created_at",
        "updated_at",
        "last_login",
    )

    def has_module_permission(self, request):
        if getattr(request.user, "role", None) == User.ROLE_STAFF_ADMIN:
            return False
        return super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        if getattr(request.user, "role", None) == User.ROLE_STAFF_ADMIN:
            return False
        return super().has_view_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        if getattr(request.user, "role", None) == User.ROLE_STAFF_ADMIN:
            return False
        if obj is not None and getattr(obj, "is_superuser", False):
            return bool(getattr(request.user, "is_superuser", False) or getattr(request.user, "role", None) == User.ROLE_SUPER_ADMIN)
        return super().has_change_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if obj.role == User.ROLE_STAFF_ADMIN:
            obj.is_staff = True
            obj.is_superuser = False
        elif obj.role in {User.ROLE_SCHOOL_ADMIN, User.ROLE_PARENT}:
            obj.is_superuser = False
            if obj.role == User.ROLE_SCHOOL_ADMIN:
                obj.is_staff = True
        super().save_model(request, obj, form, change)


@admin.register(ParentProfile)
class ParentProfileAdmin(ModelAdmin):
    list_display = ("user", "preferred_contact_method", "occupation", "created_at")
    search_fields = ("user__username", "user__email")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(SchoolAdminProfile)
class SchoolAdminProfileAdmin(ModelAdmin):
    list_display = ("user", "school", "designation", "created_at")
    list_filter = ("school__school_types", "school__boards")
    search_fields = ("user__username", "school__school_name", "designation")
    autocomplete_fields = ("user", "school")
    readonly_fields = ("created_at", "updated_at")


@admin.register(StaffAdminProfile)
class StaffAdminProfileAdmin(ModelAdmin):
    list_display = ("user", "designation", "department", "created_at")
    search_fields = ("user__username", "designation", "department")
    autocomplete_fields = ("user",)
    readonly_fields = ("created_at", "updated_at")
