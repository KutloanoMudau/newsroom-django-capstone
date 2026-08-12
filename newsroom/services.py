"""Side-effect helpers triggered when articles are approved.

These helpers keep notification logic out of views so approval actions stay
easy to test and reuse from both the HTML UI and the REST API.
"""

import logging
import os

import requests
from django.conf import settings
from django.core.mail import send_mail

from .models import Article, CustomUser

logger = logging.getLogger(__name__)


def _article_subscribers(article: Article):
    """Return readers subscribed to the article's publisher or journalist.

    Publisher-owned articles notify publisher subscribers. Independent
    journalist articles notify readers who follow that journalist.

    Args:
        article: The approved article whose subscribers should be notified.

    Returns:
        QuerySet: Distinct reader users subscribed to the article source.
    """
    subscribers = CustomUser.objects.filter(role=CustomUser.ROLE_READER)
    if article.publisher_id:
        subscribers = subscribers.filter(publisher_subscriptions=article.publisher)
    else:
        subscribers = subscribers.filter(journalist_subscriptions=article.author)
    return subscribers.distinct()


def dispatch_article_approval(article: Article):
    """Email subscribers and post an X integration payload for an approval.

    Email failures are swallowed so editorial approval is never blocked.
    Outbound HTTP failures are logged and ignored.

    Args:
        article: The article that has just been approved.
    """
    subscribers = _article_subscribers(article)
    recipients = [user.email for user in subscribers if user.email]
    if recipients:
        send_mail(
            subject=f"New approved article: {article.title}",
            message=article.content[:5000],
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=recipients,
            fail_silently=True,
        )

    payload = {
        "title": article.title,
        "article_id": article.id,
        "approved": article.approved,
    }
    endpoint = os.environ.get("X_POST_ENDPOINT", "https://example.com/x-post")
    try:
        requests.post(endpoint, json=payload, timeout=3)
    except requests.RequestException as exc:
        logger.warning("X post failed for article %s: %s", article.id, exc)
