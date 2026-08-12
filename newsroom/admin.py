"""Django admin registration for newsroom models."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Article, CustomUser, Newsletter, Publisher


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Admin configuration for the custom newsroom user model."""

    list_display = ("username", "email", "role", "affiliated_publisher", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser")
    search_fields = ("username", "email")
    fieldsets = UserAdmin.fieldsets + (
        (
            "Newsroom",
            {"fields": ("role", "affiliated_publisher")},
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Newsroom",
            {"fields": ("email", "role", "affiliated_publisher")},
        ),
    )


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Admin configuration for publishers."""

    list_display = ("name", "created_at")
    search_fields = ("name",)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Admin configuration for articles."""

    list_display = ("title", "author", "publisher", "approved", "created_at")
    list_filter = ("approved",)
    search_fields = ("title",)


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Admin configuration for newsletters."""

    list_display = ("title", "author", "created_at")
    search_fields = ("title",)
