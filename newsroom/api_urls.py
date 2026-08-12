"""URL routes for the newsroom REST API."""

from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from . import views

urlpatterns = [
    path("token/", obtain_auth_token, name="api_token"),
    path("login/", views.TokenLoginView.as_view(), name="api_login"),
    path("articles/", views.ArticleListCreateAPIView.as_view(), name="api_articles"),
    path(
        "articles/subscribed/",
        views.SubscribedArticlesAPIView.as_view(),
        name="api_articles_subscribed",
    ),
    path(
        "articles/<int:pk>/",
        views.ArticleDetailAPIView.as_view(),
        name="api_article_detail",
    ),
    path(
        "articles/<int:pk>/approve/",
        views.ArticleApproveAPIView.as_view(),
        name="api_article_approve",
    ),
    path(
        "newsletters/",
        views.NewsletterListCreateAPIView.as_view(),
        name="api_newsletters",
    ),
    path(
        "newsletters/<int:pk>/",
        views.NewsletterDetailAPIView.as_view(),
        name="api_newsletter_detail",
    ),
    path("publishers/", views.PublisherListAPIView.as_view(), name="api_publishers"),
    path(
        "publishers/create/",
        views.PublisherCreateAPIView.as_view(),
        name="api_publishers_create",
    ),
    path("users/", views.UserListAPIView.as_view(), name="api_users"),
    path(
        "subscriptions/",
        views.SubscriptionAPIView.as_view(),
        name="api_subscriptions",
    ),
    path(
        "subscriptions/journalists/<int:pk>/",
        views.JournalistSubscriptionAPIView.as_view(),
        name="api_subscribe_journalist",
    ),
    path(
        "subscriptions/publishers/<int:pk>/",
        views.PublisherSubscriptionAPIView.as_view(),
        name="api_subscribe_publisher",
    ),
]
