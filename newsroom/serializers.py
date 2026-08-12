"""DRF serializers for newsroom models."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Article, Newsletter, Publisher

User = get_user_model()


class PublisherSerializer(serializers.ModelSerializer):
    """Serialize publisher organisations."""

    class Meta:
        model = Publisher
        fields = ["id", "name", "description", "created_at"]


class UserSerializer(serializers.ModelSerializer):
    """Serialize public user profile fields."""

    class Meta:
        model = User
        fields = ["id", "username", "email", "role", "affiliated_publisher"]


class SubscriptionSerializer(serializers.Serializer):
    """Serialize and update a reader's journalist/publisher subscriptions."""

    journalists = UserSerializer(many=True, read_only=True, source="journalist_subscriptions")
    publishers = PublisherSerializer(
        many=True, read_only=True, source="publisher_subscriptions"
    )
    journalist_ids = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="journalist"),
        many=True,
        write_only=True,
        required=True,
    )
    publisher_ids = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(),
        many=True,
        write_only=True,
        required=True,
    )

    def update(self, instance, validated_data):
        """Replace the reader's subscription memberships.

        Args:
            instance: The reader user being updated.
            validated_data: Validated journalist and publisher lists.

        Returns:
            CustomUser: The updated reader instance.
        """
        journalists = validated_data["journalist_ids"]
        publishers = validated_data["publisher_ids"]
        instance.journalist_subscriptions.set(journalists)
        instance.publisher_subscriptions.set(publishers)
        return instance

    def create(self, validated_data):
        """Subscriptions are always updates on an existing reader.

        Args:
            validated_data: Validated subscription payload.

        Raises:
            serializers.ValidationError: Always, because create is unsupported.
        """
        raise serializers.ValidationError(
            "Use PUT on an authenticated reader to update subscriptions."
        )


class NewsletterSerializer(serializers.ModelSerializer):
    """Serialize newsletters constrained to approved articles."""

    author = UserSerializer(read_only=True)
    articles = serializers.PrimaryKeyRelatedField(
        queryset=Article.objects.filter(approved=True),
        many=True,
        required=False,
    )

    class Meta:
        model = Newsletter
        fields = ["id", "title", "description", "created_at", "author", "articles"]
        read_only_fields = ["created_at"]

    def validate_articles(self, articles):
        """Reject any article that has not been approved.

        Args:
            articles: Iterable of Article instances selected for the newsletter.

        Returns:
            list: The validated approved articles.

        Raises:
            serializers.ValidationError: If any article is not approved.
        """
        unapproved = [article.id for article in articles if not article.approved]
        if unapproved:
            raise serializers.ValidationError(
                f"Only approved articles may be included. Unapproved: {unapproved}"
            )
        return articles


class ArticleSerializer(serializers.ModelSerializer):
    """Serialize articles with XOR ownership validation."""

    author = UserSerializer(read_only=True)
    publisher = PublisherSerializer(read_only=True)
    author_id = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role="journalist"),
        source="author",
        write_only=True,
        required=False,
        allow_null=True,
    )
    publisher_id = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(),
        source="publisher",
        write_only=True,
        required=False,
        allow_null=True,
    )

    class Meta:
        model = Article
        fields = [
            "id",
            "title",
            "content",
            "author",
            "publisher",
            "created_at",
            "approved",
            "approved_at",
            "author_id",
            "publisher_id",
        ]
        read_only_fields = ["approved", "approved_at", "created_at"]

    def validate(self, attrs):
        """Ensure an article belongs to either a journalist or a publisher.

        Args:
            attrs: Incoming serializer attributes.

        Returns:
            dict: Validated attributes.

        Raises:
            serializers.ValidationError: When ownership rules are violated.
        """
        author = attrs.get("author", getattr(self.instance, "author", None))
        publisher = attrs.get("publisher", getattr(self.instance, "publisher", None))
        request = self.context.get("request")
        if (
            request
            and request.method == "POST"
            and request.user.role == "journalist"
            and not author
            and not publisher
        ):
            return attrs
        if bool(author) == bool(publisher):
            raise serializers.ValidationError(
                "Provide either journalist author or publisher for the article."
            )
        return attrs
