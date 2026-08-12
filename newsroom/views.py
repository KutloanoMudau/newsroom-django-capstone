"""Web views and REST API endpoints for the newsroom application."""

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.authtoken.views import ObtainAuthToken
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .forms import (
    ArticleApprovalForm,
    ArticleForm,
    AssignPublisherStaffForm,
    NewsletterForm,
    PublisherForm,
    RegistrationForm,
)
from .models import Article, CustomUser, Newsletter, Publisher
from .permissions import (
    CanReadArticles,
    IsEditorForApprove,
    IsJournalistForCreate,
    IsReader,
)
from .serializers import (
    ArticleSerializer,
    NewsletterSerializer,
    PublisherSerializer,
    SubscriptionSerializer,
    UserSerializer,
)
from .services import dispatch_article_approval


def _is_reader(user):
    """Return True if the authenticated user is a reader.

    Args:
        user: The Django user instance to inspect.

    Returns:
        bool: Whether the user has the reader role.
    """
    return user.is_authenticated and user.role == CustomUser.ROLE_READER


def _is_editor(user):
    """Return True if the authenticated user is an editor.

    Args:
        user: The Django user instance to inspect.

    Returns:
        bool: Whether the user has editor privileges.
    """
    return (
        user.is_authenticated
        and (
            user.role == CustomUser.ROLE_EDITOR
            or user.groups.filter(name="Editor").exists()
        )
    )


def _is_staff_creator(user):
    """Return True if the user may create newsletters.

    Args:
        user: The Django user instance to inspect.

    Returns:
        bool: Whether the user is an editor or journalist.
    """
    return user.is_authenticated and user.role in (
        CustomUser.ROLE_EDITOR,
        CustomUser.ROLE_JOURNALIST,
    )


def _is_journalist(user):
    """Return True if the authenticated user is a journalist.

    Args:
        user: The Django user instance to inspect.

    Returns:
        bool: Whether the user has the journalist role.
    """
    return user.is_authenticated and user.role == CustomUser.ROLE_JOURNALIST


def _can_manage_article(user, article):
    """Return True if the user may edit or delete the given article.

    Args:
        user: The requesting user.
        article: The article to manage.

    Returns:
        bool: Whether management is allowed.
    """
    if not user.is_authenticated:
        return False
    if _is_editor(user):
        return True
    return (
        user.role == CustomUser.ROLE_JOURNALIST
        and article.author_id == user.id
    )


def _can_manage_newsletter(user, newsletter):
    """Return True if the user may edit or delete the given newsletter.

    Args:
        user: The requesting user.
        newsletter: The newsletter to manage.

    Returns:
        bool: Whether management is allowed.
    """
    if not user.is_authenticated:
        return False
    if _is_editor(user):
        return True
    return (
        user.role == CustomUser.ROLE_JOURNALIST
        and newsletter.author_id == user.id
    )


def login_view(request):
    """Authenticate a user with username and password.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Login form or redirect to the article list.
    """
    if request.user.is_authenticated:
        return redirect("article_list")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect("article_list")
        messages.error(request, "Invalid credentials.")
    return render(request, "newsroom/login.html")


def register_view(request):
    """Register a new user with a unique email and optional publisher affiliation.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Registration form or redirect after successful signup.
    """
    if request.user.is_authenticated:
        return redirect("article_list")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created successfully.")
            return redirect("article_list")
    else:
        form = RegistrationForm()
    return render(request, "newsroom/register.html", {"form": form})


def logout_view(request):
    """Log the current user out and redirect to the login page.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponseRedirect: Redirect to the login page.
    """
    logout(request)
    messages.info(request, "You have been logged out.")
    return redirect("login")


@login_required
def article_list(request):
    """Display all approved articles to authenticated users.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Rendered article list page.
    """
    articles = Article.objects.filter(approved=True).select_related(
        "author", "publisher"
    )
    subscribed_journalist_ids = set()
    subscribed_publisher_ids = set()
    if _is_reader(request.user):
        subscribed_journalist_ids = set(
            request.user.journalist_subscriptions.values_list("id", flat=True)
        )
        subscribed_publisher_ids = set(
            request.user.publisher_subscriptions.values_list("id", flat=True)
        )
    return render(
        request,
        "newsroom/article_list.html",
        {
            "articles": articles,
            "subscribed_journalist_ids": subscribed_journalist_ids,
            "subscribed_publisher_ids": subscribed_publisher_ids,
        },
    )


@login_required
@user_passes_test(_is_reader)
def manage_subscriptions(request):
    """Let readers browse and manage journalist/publisher subscriptions.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Subscription management page.
    """
    journalists = CustomUser.objects.filter(
        role=CustomUser.ROLE_JOURNALIST
    ).select_related("affiliated_publisher").order_by("username")
    publishers = Publisher.objects.all()
    subscribed_journalist_ids = set(
        request.user.journalist_subscriptions.values_list("id", flat=True)
    )
    subscribed_publisher_ids = set(
        request.user.publisher_subscriptions.values_list("id", flat=True)
    )
    return render(
        request,
        "newsroom/manage_subscriptions.html",
        {
            "journalists": journalists,
            "publishers": publishers,
            "subscribed_journalist_ids": subscribed_journalist_ids,
            "subscribed_publisher_ids": subscribed_publisher_ids,
        },
    )


@login_required
@user_passes_test(_is_reader)
def subscribed_articles(request):
    """Show approved articles from the reader's subscriptions.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Subscribed articles feed page.
    """
    articles = (
        Article.objects.filter(approved=True)
        .filter(
            Q(publisher__in=request.user.publisher_subscriptions.all())
            | Q(author__in=request.user.journalist_subscriptions.all())
        )
        .select_related("author", "publisher")
        .distinct()
    )
    return render(
        request,
        "newsroom/subscribed_articles.html",
        {"articles": articles},
    )


@login_required
@user_passes_test(_is_reader)
def subscribe_journalist(request, pk):
    """Subscribe the current reader to a journalist.

    Args:
        request: The HTTP request.
        pk: Primary key of the journalist user.

    Returns:
        HttpResponseRedirect: Redirect back to the previous page.
    """
    if request.method != "POST":
        return redirect("manage_subscriptions")
    journalist = get_object_or_404(
        CustomUser, pk=pk, role=CustomUser.ROLE_JOURNALIST
    )
    request.user.journalist_subscriptions.add(journalist)
    messages.success(request, f"Subscribed to journalist {journalist.username}.")
    return redirect(request.POST.get("next") or "manage_subscriptions")


@login_required
@user_passes_test(_is_reader)
def unsubscribe_journalist(request, pk):
    """Unsubscribe the current reader from a journalist.

    Args:
        request: The HTTP request.
        pk: Primary key of the journalist user.

    Returns:
        HttpResponseRedirect: Redirect back to the previous page.
    """
    if request.method != "POST":
        return redirect("manage_subscriptions")
    journalist = get_object_or_404(
        CustomUser, pk=pk, role=CustomUser.ROLE_JOURNALIST
    )
    request.user.journalist_subscriptions.remove(journalist)
    messages.info(request, f"Unsubscribed from journalist {journalist.username}.")
    return redirect(request.POST.get("next") or "manage_subscriptions")


@login_required
@user_passes_test(_is_reader)
def subscribe_publisher(request, pk):
    """Subscribe the current reader to a publisher.

    Args:
        request: The HTTP request.
        pk: Primary key of the publisher.

    Returns:
        HttpResponseRedirect: Redirect back to the previous page.
    """
    if request.method != "POST":
        return redirect("manage_subscriptions")
    publisher = get_object_or_404(Publisher, pk=pk)
    request.user.publisher_subscriptions.add(publisher)
    messages.success(request, f'Subscribed to publisher "{publisher.name}".')
    return redirect(request.POST.get("next") or "manage_subscriptions")


@login_required
@user_passes_test(_is_reader)
def unsubscribe_publisher(request, pk):
    """Unsubscribe the current reader from a publisher.

    Args:
        request: The HTTP request.
        pk: Primary key of the publisher.

    Returns:
        HttpResponseRedirect: Redirect back to the previous page.
    """
    if request.method != "POST":
        return redirect("manage_subscriptions")
    publisher = get_object_or_404(Publisher, pk=pk)
    request.user.publisher_subscriptions.remove(publisher)
    messages.info(request, f'Unsubscribed from publisher "{publisher.name}".')
    return redirect(request.POST.get("next") or "manage_subscriptions")


@login_required
@user_passes_test(_is_editor)
def pending_articles(request):
    """List articles awaiting editorial approval.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Rendered pending-articles review page.
    """
    articles = Article.objects.filter(approved=False).select_related(
        "author", "publisher"
    )
    return render(request, "newsroom/pending_articles.html", {"articles": articles})


@login_required
def approve_article(request, pk):
    """Allow an editor to edit and approve or update a pending article.

    Args:
        request: The HTTP request.
        pk: Primary key of the article to review.

    Returns:
        HttpResponse: Approval form or redirect after saving.
    """
    if not _is_editor(request.user):
        return HttpResponseForbidden("Only editors can approve articles.")

    article = get_object_or_404(Article, pk=pk)
    was_approved = article.approved
    if request.method == "POST":
        form = ArticleApprovalForm(request.POST, instance=article)
        if form.is_valid():
            article = form.save(commit=False)
            if article.approved and not was_approved:
                article.mark_approved(request.user)
                dispatch_article_approval(article)
            else:
                article.save()
            messages.success(request, "Article updated.")
            return redirect("pending_articles")
    else:
        form = ArticleApprovalForm(instance=article)
    return render(
        request,
        "newsroom/approve_article.html",
        {"form": form, "article": article},
    )


@login_required
@user_passes_test(_is_editor)
def manage_publishers(request):
    """Let editors create publishers and assign editors/journalists.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Publisher management page.
    """
    publisher_form = PublisherForm()
    assign_form = AssignPublisherStaffForm()

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create_publisher":
            publisher_form = PublisherForm(request.POST)
            if publisher_form.is_valid():
                publisher = publisher_form.save()
                request.user.affiliated_publisher = publisher
                request.user.save(update_fields=["affiliated_publisher"])
                messages.success(request, f'Publisher "{publisher.name}" created.')
                return redirect("manage_publishers")
        elif action == "assign_staff":
            assign_form = AssignPublisherStaffForm(request.POST)
            if assign_form.is_valid():
                user = assign_form.save()
                messages.success(
                    request,
                    f"{user.username} assigned to {user.affiliated_publisher.name}.",
                )
                return redirect("manage_publishers")

    publishers = Publisher.objects.prefetch_related("staff_members").all()
    return render(
        request,
        "newsroom/manage_publishers.html",
        {
            "publisher_form": publisher_form,
            "assign_form": assign_form,
            "publishers": publishers,
        },
    )


@login_required
@user_passes_test(_is_journalist)
def my_articles(request):
    """List the logged-in journalist's articles for management.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Rendered article management page.
    """
    articles = Article.objects.filter(author=request.user).select_related(
        "author", "publisher"
    )
    return render(
        request,
        "newsroom/my_articles.html",
        {"articles": articles},
    )


@login_required
@user_passes_test(_is_journalist)
def article_create(request):
    """Allow a journalist to submit a new article for editorial review.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Article form or redirect after submission.
    """
    if request.method == "POST":
        # Pass author before validation so model XOR ownership succeeds.
        form = ArticleForm(request.POST, author=request.user)
        if form.is_valid():
            article = form.save(commit=False)
            article.author = request.user
            article.publisher = None
            article.approved = False
            article.save()
            messages.success(
                request,
                "Article submitted. It will appear after editor approval.",
            )
            return redirect("my_articles")
    else:
        form = ArticleForm(author=request.user)
    return render(
        request,
        "newsroom/article_form.html",
        {"form": form, "page_title": "Submit Article", "submit_label": "Submit article"},
    )


@login_required
def article_edit(request, pk):
    """Allow a journalist or editor to update an article.

    Journalist edits of previously approved articles reset approval so the
    piece returns to the editorial queue.

    Args:
        request: The HTTP request.
        pk: Primary key of the article.

    Returns:
        HttpResponse: Edit form or redirect after saving.
    """
    article = get_object_or_404(Article, pk=pk)
    if not _can_manage_article(request.user, article):
        return HttpResponseForbidden("You cannot edit this article.")

    if request.method == "POST":
        if _is_editor(request.user):
            form = ArticleApprovalForm(request.POST, instance=article)
            was_approved = article.approved
            if form.is_valid():
                article = form.save(commit=False)
                if article.approved and not was_approved:
                    article.mark_approved(request.user)
                    dispatch_article_approval(article)
                else:
                    article.save()
                messages.success(request, "Article updated.")
                return redirect("pending_articles" if not article.approved else "article_list")
        else:
            form = ArticleForm(request.POST, instance=article, author=article.author)
            if form.is_valid():
                article = form.save(commit=False)
                if article.approved:
                    article.approved = False
                    article.approved_at = None
                    article.approved_by = None
                article.save()
                messages.success(
                    request,
                    "Article updated and returned to the review queue.",
                )
                return redirect("my_articles")
    else:
        if _is_editor(request.user):
            form = ArticleApprovalForm(instance=article)
        else:
            form = ArticleForm(instance=article, author=article.author)

    template = (
        "newsroom/approve_article.html"
        if _is_editor(request.user)
        else "newsroom/article_form.html"
    )
    return render(
        request,
        template,
        {
            "form": form,
            "article": article,
            "page_title": "Edit Article",
            "submit_label": "Save changes",
        },
    )


@login_required
def article_delete(request, pk):
    """Allow a journalist or editor to delete an article.

    Args:
        request: The HTTP request.
        pk: Primary key of the article.

    Returns:
        HttpResponse: Confirmation page or redirect after deletion.
    """
    article = get_object_or_404(Article, pk=pk)
    if not _can_manage_article(request.user, article):
        return HttpResponseForbidden("You cannot delete this article.")

    if request.method == "POST":
        article.delete()
        messages.success(request, "Article deleted.")
        if _is_editor(request.user):
            return redirect("pending_articles")
        return redirect("my_articles")

    if _is_journalist(request.user):
        cancel_url = "my_articles"
    elif article.approved:
        cancel_url = "article_list"
    else:
        cancel_url = "pending_articles"

    return render(
        request,
        "newsroom/confirm_delete.html",
        {
            "object": article,
            "object_type": "article",
            "cancel_url": cancel_url,
        },
    )


@login_required
def newsletter_list(request):
    """List newsletters for all authenticated users.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Rendered newsletter list page.
    """
    newsletters = Newsletter.objects.select_related("author").prefetch_related(
        "articles"
    )
    return render(
        request,
        "newsroom/newsletter_list.html",
        {"newsletters": newsletters},
    )


@login_required
def newsletter_detail(request, pk):
    """Show a single newsletter and its included articles.

    Args:
        request: The HTTP request.
        pk: Primary key of the newsletter.

    Returns:
        HttpResponse: Rendered newsletter detail page.
    """
    newsletter = get_object_or_404(
        Newsletter.objects.select_related("author").prefetch_related("articles"),
        pk=pk,
    )
    can_manage = _can_manage_newsletter(request.user, newsletter)
    return render(
        request,
        "newsroom/newsletter_detail.html",
        {"newsletter": newsletter, "can_manage": can_manage},
    )


@login_required
@user_passes_test(_is_staff_creator)
def newsletter_create(request):
    """Create a newsletter using only approved articles.

    Args:
        request: The HTTP request.

    Returns:
        HttpResponse: Newsletter form or redirect after creation.
    """
    if request.method == "POST":
        form = NewsletterForm(request.POST)
        if form.is_valid():
            newsletter = form.save(commit=False)
            newsletter.author = request.user
            newsletter.save()
            form.save_m2m()
            messages.success(request, "Newsletter created.")
            return redirect("newsletter_list")
    else:
        form = NewsletterForm()
    return render(
        request,
        "newsroom/newsletter_form.html",
        {
            "form": form,
            "page_title": "Create Newsletter",
            "submit_label": "Create newsletter",
        },
    )


@login_required
def newsletter_edit(request, pk):
    """Allow editors or the authoring journalist to update a newsletter.

    Args:
        request: The HTTP request.
        pk: Primary key of the newsletter.

    Returns:
        HttpResponse: Edit form or redirect after saving.
    """
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if not _can_manage_newsletter(request.user, newsletter):
        return HttpResponseForbidden("You cannot edit this newsletter.")

    if request.method == "POST":
        form = NewsletterForm(request.POST, instance=newsletter)
        if form.is_valid():
            form.save()
            messages.success(request, "Newsletter updated.")
            return redirect("newsletter_detail", pk=newsletter.pk)
    else:
        form = NewsletterForm(instance=newsletter)
    return render(
        request,
        "newsroom/newsletter_form.html",
        {
            "form": form,
            "newsletter": newsletter,
            "page_title": "Edit Newsletter",
            "submit_label": "Save changes",
        },
    )


@login_required
def newsletter_delete(request, pk):
    """Allow editors or the authoring journalist to delete a newsletter.

    Args:
        request: The HTTP request.
        pk: Primary key of the newsletter.

    Returns:
        HttpResponse: Confirmation page or redirect after deletion.
    """
    newsletter = get_object_or_404(Newsletter, pk=pk)
    if not _can_manage_newsletter(request.user, newsletter):
        return HttpResponseForbidden("You cannot delete this newsletter.")

    if request.method == "POST":
        newsletter.delete()
        messages.success(request, "Newsletter deleted.")
        return redirect("newsletter_list")

    return render(
        request,
        "newsroom/confirm_delete.html",
        {
            "object": newsletter,
            "object_type": "newsletter",
            "cancel_url": "newsletter_list",
        },
    )


class TokenLoginView(ObtainAuthToken):
    """Issue an auth token together with basic user metadata."""

    def post(self, request, *args, **kwargs):
        """Authenticate and return token plus role information.

        Args:
            request: The DRF request containing credentials.
            *args: Positional arguments forwarded to the parent view.
            **kwargs: Keyword arguments forwarded to the parent view.

        Returns:
            Response: Token payload including user id, username, and role.
        """
        response = super().post(request, *args, **kwargs)
        token = Token.objects.get(key=response.data["token"])
        return Response(
            {
                "token": token.key,
                "user_id": token.user_id,
                "username": token.user.username,
                "role": token.user.role,
            }
        )


class ArticleListCreateAPIView(generics.ListCreateAPIView):
    """List articles and allow journalists to create new ones."""

    serializer_class = ArticleSerializer
    permission_classes = [CanReadArticles, IsJournalistForCreate]

    def get_queryset(self):
        """Return role-filtered articles for the current user.

        Returns:
            QuerySet: Approved articles for readers; all articles otherwise.
        """
        queryset = Article.objects.select_related("author", "publisher")
        user = self.request.user
        if user.role == CustomUser.ROLE_READER:
            return queryset.filter(approved=True)
        return queryset

    def perform_create(self, serializer):
        """Persist a new article authored by the requesting journalist.

        Args:
            serializer: Validated article serializer instance.
        """
        serializer.save(author=self.request.user, publisher=None)


class SubscribedArticlesAPIView(generics.ListAPIView):
    """Return approved articles matching a reader's subscriptions."""

    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Build the subscription feed for the authenticated reader.

        Returns:
            QuerySet: Matching approved articles, or empty for non-readers.
        """
        user = self.request.user
        if user.role != CustomUser.ROLE_READER:
            return Article.objects.none()
        return (
            Article.objects.filter(approved=True)
            .filter(
                Q(publisher__in=user.publisher_subscriptions.all())
                | Q(author__in=user.journalist_subscriptions.all())
            )
            .select_related("author", "publisher")
            .distinct()
        )


class ArticleDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a single article."""

    serializer_class = ArticleSerializer
    permission_classes = [CanReadArticles]

    def get_queryset(self):
        """Return articles visible to the requesting user.

        Returns:
            QuerySet: Approved articles for readers; all articles otherwise.
        """
        queryset = Article.objects.select_related("author", "publisher")
        if self.request.user.role == CustomUser.ROLE_READER:
            return queryset.filter(approved=True)
        return queryset

    def update(self, request, *args, **kwargs):
        """Update an article when the requester is an editor or journalist.

        Args:
            request: The DRF request.
            *args: Positional arguments.
            **kwargs: Keyword arguments including object lookup.

        Returns:
            Response: Updated article payload or 403 if forbidden.
        """
        if request.user.role not in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]:
            return Response(status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """Delete an article when the requester is an editor or journalist.

        Args:
            request: The DRF request.
            *args: Positional arguments.
            **kwargs: Keyword arguments including object lookup.

        Returns:
            Response: Empty 204 response or 403 if forbidden.
        """
        if request.user.role not in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]:
            return Response(status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


class ArticleApproveAPIView(APIView):
    """Approve a pending article and trigger notification side effects."""

    permission_classes = [IsEditorForApprove]

    def post(self, request, pk):
        """Approve the article identified by ``pk``.

        Args:
            request: The DRF request.
            pk: Primary key of the article.

        Returns:
            Response: Confirmation payload with the article id.
        """
        article = get_object_or_404(Article, pk=pk)
        if not article.approved:
            article.mark_approved(request.user)
            dispatch_article_approval(article)
        return Response({"approved": True, "article_id": article.id})


class NewsletterListAPIView(generics.ListAPIView):
    """List all newsletters for authenticated users."""

    queryset = Newsletter.objects.select_related("author").prefetch_related("articles")
    serializer_class = NewsletterSerializer
    permission_classes = [IsAuthenticated]


class NewsletterListCreateAPIView(generics.ListCreateAPIView):
    """List newsletters and allow staff to create ones from approved articles."""

    queryset = Newsletter.objects.select_related("author").prefetch_related("articles")
    serializer_class = NewsletterSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        """Create a newsletter authored by the requesting staff member.

        Args:
            serializer: Validated newsletter serializer instance.

        Raises:
            PermissionDenied: If the user is not an editor or journalist.
        """
        if self.request.user.role not in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]:
            raise PermissionDenied(
                "Only editors and journalists can create newsletters."
            )
        serializer.save(author=self.request.user)


class NewsletterDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a newsletter."""

    queryset = Newsletter.objects.select_related("author").prefetch_related("articles")
    serializer_class = NewsletterSerializer
    permission_classes = [IsAuthenticated]

    def update(self, request, *args, **kwargs):
        """Update a newsletter when the requester is staff.

        Args:
            request: The DRF request.
            *args: Positional arguments.
            **kwargs: Keyword arguments including object lookup.

        Returns:
            Response: Updated newsletter payload or 403 if forbidden.
        """
        if request.user.role not in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]:
            return Response(status=status.HTTP_403_FORBIDDEN)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        """Delete a newsletter when the requester is staff.

        Args:
            request: The DRF request.
            *args: Positional arguments.
            **kwargs: Keyword arguments including object lookup.

        Returns:
            Response: Empty 204 response or 403 if forbidden.
        """
        if request.user.role not in [
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ]:
            return Response(status=status.HTTP_403_FORBIDDEN)
        return super().destroy(request, *args, **kwargs)


class PublisherListAPIView(generics.ListAPIView):
    """List all publishers."""

    queryset = Publisher.objects.all()
    serializer_class = PublisherSerializer
    permission_classes = [IsAuthenticated]


class PublisherCreateAPIView(generics.CreateAPIView):
    """Allow editors to create publishers via the API."""

    queryset = Publisher.objects.all()
    serializer_class = PublisherSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        """Create a publisher and affiliate the requesting editor.

        Args:
            serializer: Validated publisher serializer instance.

        Raises:
            PermissionDenied: If the user is not an editor.
        """
        if self.request.user.role != CustomUser.ROLE_EDITOR:
            raise PermissionDenied("Only editors can create publishers.")
        publisher = serializer.save()
        self.request.user.affiliated_publisher = publisher
        self.request.user.save(update_fields=["affiliated_publisher"])


class UserListAPIView(generics.ListAPIView):
    """List application users."""

    queryset = CustomUser.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]


class SubscriptionAPIView(APIView):
    """Create, read, update, and clear a reader's subscription lists."""

    permission_classes = [IsReader]

    def get(self, request):
        """Return the reader's current journalist and publisher subscriptions.

        Args:
            request: The DRF request.

        Returns:
            Response: Serialized subscription payload.
        """
        return Response(SubscriptionSerializer(request.user).data)

    def put(self, request):
        """Replace the reader's journalist and publisher subscriptions.

        Args:
            request: The DRF request containing full subscription lists.

        Returns:
            Response: Updated subscription payload or validation errors.
        """
        serializer = SubscriptionSerializer(
            request.user, data=request.data, partial=False
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request):
        """Clear all of the reader's subscriptions.

        Args:
            request: The DRF request.

        Returns:
            Response: Empty subscription payload after clearing.
        """
        request.user.journalist_subscriptions.clear()
        request.user.publisher_subscriptions.clear()
        return Response(SubscriptionSerializer(request.user).data)


class JournalistSubscriptionAPIView(APIView):
    """Subscribe or unsubscribe a reader to a single journalist."""

    permission_classes = [IsReader]

    def post(self, request, pk):
        """Subscribe the reader to the journalist identified by ``pk``.

        Args:
            request: The DRF request.
            pk: Primary key of the journalist.

        Returns:
            Response: Confirmation payload.
        """
        journalist = get_object_or_404(
            CustomUser, pk=pk, role=CustomUser.ROLE_JOURNALIST
        )
        request.user.journalist_subscriptions.add(journalist)
        return Response(
            {
                "subscribed": True,
                "type": "journalist",
                "id": journalist.id,
                "username": journalist.username,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, pk):
        """Unsubscribe the reader from the journalist identified by ``pk``.

        Args:
            request: The DRF request.
            pk: Primary key of the journalist.

        Returns:
            Response: Confirmation payload.
        """
        journalist = get_object_or_404(
            CustomUser, pk=pk, role=CustomUser.ROLE_JOURNALIST
        )
        request.user.journalist_subscriptions.remove(journalist)
        return Response(
            {
                "subscribed": False,
                "type": "journalist",
                "id": journalist.id,
                "username": journalist.username,
            }
        )


class PublisherSubscriptionAPIView(APIView):
    """Subscribe or unsubscribe a reader to a single publisher."""

    permission_classes = [IsReader]

    def post(self, request, pk):
        """Subscribe the reader to the publisher identified by ``pk``.

        Args:
            request: The DRF request.
            pk: Primary key of the publisher.

        Returns:
            Response: Confirmation payload.
        """
        publisher = get_object_or_404(Publisher, pk=pk)
        request.user.publisher_subscriptions.add(publisher)
        return Response(
            {
                "subscribed": True,
                "type": "publisher",
                "id": publisher.id,
                "name": publisher.name,
            },
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, pk):
        """Unsubscribe the reader from the publisher identified by ``pk``.

        Args:
            request: The DRF request.
            pk: Primary key of the publisher.

        Returns:
            Response: Confirmation payload.
        """
        publisher = get_object_or_404(Publisher, pk=pk)
        request.user.publisher_subscriptions.remove(publisher)
        return Response(
            {
                "subscribed": False,
                "type": "publisher",
                "id": publisher.id,
                "name": publisher.name,
            }
        )
