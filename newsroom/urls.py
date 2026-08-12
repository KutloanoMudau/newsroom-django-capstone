"""URL routes for the newsroom HTML interface."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("register/", views.register_view, name="register"),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="newsroom/password_reset_form.html",
            email_template_name="newsroom/password_reset_email.html",
            subject_template_name="newsroom/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="newsroom/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="newsroom/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="newsroom/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
    path("", views.article_list, name="article_list"),
    path("editor/pending/", views.pending_articles, name="pending_articles"),
    path(
        "editor/articles/<int:pk>/approve/",
        views.approve_article,
        name="approve_article",
    ),
    path("editor/publishers/", views.manage_publishers, name="manage_publishers"),
    path("articles/mine/", views.my_articles, name="my_articles"),
    path("articles/create/", views.article_create, name="article_create"),
    path("articles/<int:pk>/edit/", views.article_edit, name="article_edit"),
    path("articles/<int:pk>/delete/", views.article_delete, name="article_delete"),
    path("newsletters/", views.newsletter_list, name="newsletter_list"),
    path("newsletters/create/", views.newsletter_create, name="newsletter_create"),
    path("newsletters/<int:pk>/", views.newsletter_detail, name="newsletter_detail"),
    path("newsletters/<int:pk>/edit/", views.newsletter_edit, name="newsletter_edit"),
    path(
        "newsletters/<int:pk>/delete/",
        views.newsletter_delete,
        name="newsletter_delete",
    ),
    path(
        "subscriptions/",
        views.manage_subscriptions,
        name="manage_subscriptions",
    ),
    path(
        "subscriptions/feed/",
        views.subscribed_articles,
        name="subscribed_articles",
    ),
    path(
        "subscriptions/journalists/<int:pk>/subscribe/",
        views.subscribe_journalist,
        name="subscribe_journalist",
    ),
    path(
        "subscriptions/journalists/<int:pk>/unsubscribe/",
        views.unsubscribe_journalist,
        name="unsubscribe_journalist",
    ),
    path(
        "subscriptions/publishers/<int:pk>/subscribe/",
        views.subscribe_publisher,
        name="subscribe_publisher",
    ),
    path(
        "subscriptions/publishers/<int:pk>/unsubscribe/",
        views.unsubscribe_publisher,
        name="unsubscribe_publisher",
    ),
]
