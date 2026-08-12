"""Domain models for the newsroom application.

Defines publishers, role-aware users, articles with approval workflow,
and newsletters composed of approved articles.

Models
------
* :class:`Publisher` — organisations that employ editors/journalists
* :class:`CustomUser` — authenticated user with a newsroom role
* :class:`Article` — content item awaiting or granted editorial approval
* :class:`Newsletter` — curated set of approved articles
"""

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Publisher(models.Model):
    """A publishing organisation that owns articles and employs staff."""

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        """Return the publisher display name."""
        return self.name


class CustomUser(AbstractUser):
    """Application user with a newsroom role and optional publisher affiliation."""

    ROLE_READER = "reader"
    ROLE_EDITOR = "editor"
    ROLE_JOURNALIST = "journalist"
    ROLE_CHOICES = [
        (ROLE_READER, "Reader"),
        (ROLE_EDITOR, "Editor"),
        (ROLE_JOURNALIST, "Journalist"),
    ]

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    affiliated_publisher = models.ForeignKey(
        Publisher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="staff_members",
        help_text="Publisher that employs this editor or journalist.",
    )
    publisher_subscriptions = models.ManyToManyField(
        Publisher,
        blank=True,
        related_name="subscribed_readers",
    )
    journalist_subscriptions = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="subscribed_by_readers",
        limit_choices_to={"role": ROLE_JOURNALIST},
    )

    REQUIRED_FIELDS = ["email", "role"]

    @property
    def is_reader(self):
        """Return True when the user has the reader role."""
        return self.role == self.ROLE_READER

    @property
    def is_editor(self):
        """Return True when the user has the editor role."""
        return self.role == self.ROLE_EDITOR

    @property
    def is_journalist(self):
        """Return True when the user has the journalist role."""
        return self.role == self.ROLE_JOURNALIST


class Article(models.Model):
    """A news article owned by either a journalist or a publisher."""

    title = models.CharField(max_length=255)
    content = models.TextField()
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="independent_articles",
        null=True,
        blank=True,
        limit_choices_to={"role": CustomUser.ROLE_JOURNALIST},
    )
    publisher = models.ForeignKey(
        Publisher,
        on_delete=models.CASCADE,
        related_name="articles",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=False)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        CustomUser,
        on_delete=models.SET_NULL,
        related_name="approved_articles",
        null=True,
        blank=True,
        limit_choices_to={"role": CustomUser.ROLE_EDITOR},
    )

    class Meta:
        ordering = ["-created_at"]

    def clean(self):
        """Validate that ownership is exactly one of journalist or publisher."""
        has_author = self.author is not None
        has_publisher = self.publisher is not None
        if has_author == has_publisher:
            raise ValidationError(
                "An article must belong to either a journalist or a publisher."
            )

    def mark_approved(self, editor):
        """Mark the article approved by the given editor and persist timestamps.

        Args:
            editor: The editor user performing the approval.
        """
        self.approved = True
        self.approved_at = timezone.now()
        self.approved_by = editor
        self.save(update_fields=["approved", "approved_at", "approved_by"])

    def __str__(self):
        """Return the article title."""
        return self.title


class Newsletter(models.Model):
    """A curated collection of approved articles authored by staff."""

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="independent_newsletters",
        limit_choices_to={
            "role__in": [CustomUser.ROLE_JOURNALIST, CustomUser.ROLE_EDITOR],
        },
    )
    articles = models.ManyToManyField(
        Article,
        related_name="newsletters",
        blank=True,
        limit_choices_to={"approved": True},
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        """Return the newsletter title."""
        return self.title
