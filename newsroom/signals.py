"""Django signal handlers for role groups and subscription hygiene."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db.models.signals import post_migrate, post_save
from django.dispatch import receiver

User = get_user_model()


def _assign_group_permissions(group_name, codenames):
    """Create or update a Django auth group with the given permissions.

    Args:
        group_name: Name of the group to create or update.
        codenames: Iterable of permission codenames to assign.

    Returns:
        Group: The configured Django auth group.
    """
    group, _ = Group.objects.get_or_create(name=group_name)
    permissions = Permission.objects.filter(codename__in=codenames)
    group.permissions.set(permissions)
    return group


@receiver(post_migrate)
def create_roles_and_permissions(sender, **kwargs):
    """Ensure Reader, Editor, and Journalist groups exist after migrate.

    Args:
        sender: The app config that finished migrating.
        **kwargs: Additional signal keyword arguments.
    """
    if sender.name != "newsroom":
        return

    reader = _assign_group_permissions(
        "Reader",
        [
            "view_article",
            "view_newsletter",
            "view_publisher",
        ],
    )
    editor = _assign_group_permissions(
        "Editor",
        [
            "view_article",
            "change_article",
            "delete_article",
            "view_newsletter",
            "change_newsletter",
            "delete_newsletter",
            "view_publisher",
            "add_publisher",
            "change_publisher",
        ],
    )
    journalist = _assign_group_permissions(
        "Journalist",
        [
            "add_article",
            "view_article",
            "change_article",
            "delete_article",
            "add_newsletter",
            "view_newsletter",
            "change_newsletter",
            "delete_newsletter",
            "view_publisher",
        ],
    )
    # Silence linting about unused variables in local scope.
    _ = (reader, editor, journalist)


@receiver(post_save, sender=User)
def assign_group_from_role(sender, instance, created, **kwargs):
    """Keep Django group membership aligned with the user's role field.

    Args:
        sender: The CustomUser model class.
        instance: The saved user instance.
        created: Whether this save created a new user.
        **kwargs: Additional signal keyword arguments.
    """
    role_map = {
        User.ROLE_READER: "Reader",
        User.ROLE_EDITOR: "Editor",
        User.ROLE_JOURNALIST: "Journalist",
    }
    group_name = role_map.get(instance.role)
    if not group_name:
        return
    group = Group.objects.filter(name=group_name).first()
    if group:
        instance.groups.clear()
        instance.groups.add(group)

    # Enforce role-specific "None" semantics for reader subscription fields.
    if instance.role != User.ROLE_READER:
        instance.publisher_subscriptions.clear()
        instance.journalist_subscriptions.clear()
