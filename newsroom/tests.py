"""Automated tests for role-based API behaviour and model constraints."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from .models import Article, Newsletter, Publisher

User = get_user_model()


class APIRoleTests(TestCase):
    """Verify REST API authorization and subscription behaviour by role."""

    def setUp(self):
        """Create users, publishers, and sample articles for API tests."""
        self.client = APIClient()
        self.publisher = Publisher.objects.create(name="Daily Planet")
        self.reader = User.objects.create_user(
            username="reader1",
            password="testpass123",
            role=User.ROLE_READER,
            email="reader@example.com",
        )
        self.editor = User.objects.create_user(
            username="editor1",
            password="testpass123",
            role=User.ROLE_EDITOR,
            email="editor@example.com",
        )
        self.journalist = User.objects.create_user(
            username="journalist1",
            password="testpass123",
            role=User.ROLE_JOURNALIST,
            email="journalist@example.com",
        )
        self.other_journalist = User.objects.create_user(
            username="journalist2",
            password="testpass123",
            role=User.ROLE_JOURNALIST,
            email="journalist2@example.com",
        )
        self.reader.publisher_subscriptions.add(self.publisher)
        self.reader.journalist_subscriptions.add(self.journalist)

        self.approved_from_subscribed = Article.objects.create(
            title="Subscribed Publisher Story",
            content="Approved and subscribed.",
            publisher=self.publisher,
            approved=True,
        )
        self.approved_from_journalist = Article.objects.create(
            title="Independent Piece",
            content="From subscribed journalist.",
            author=self.journalist,
            approved=True,
        )
        self.not_subscribed = Article.objects.create(
            title="Other journalist content",
            content="Should not be in feed.",
            author=self.other_journalist,
            approved=True,
        )
        self.pending_article = Article.objects.create(
            title="Pending Review",
            content="Needs editor approval.",
            author=self.journalist,
            approved=False,
        )

    def _auth(self, user):
        """Attach a token credential for the given user to the API client.

        Args:
            user: The user to authenticate as.
        """
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_authenticated_access_required(self):
        """Unauthenticated clients must not list articles."""
        response = self.client.get("/api/articles/")
        self.assertEqual(response.status_code, 401)

    def test_reader_gets_only_subscribed_articles(self):
        """Readers only see approved articles from their subscriptions."""
        self._auth(self.reader)
        response = self.client.get("/api/articles/subscribed/")
        self.assertEqual(response.status_code, 200)
        titles = {item["title"] for item in response.json()}
        self.assertIn(self.approved_from_subscribed.title, titles)
        self.assertIn(self.approved_from_journalist.title, titles)
        self.assertNotIn(self.not_subscribed.title, titles)

    def test_journalist_can_create_article(self):
        """Journalists may create articles via the API."""
        self._auth(self.journalist)
        payload = {
            "title": "Created by journalist",
            "content": "Body text",
            "author_id": self.journalist.id,
        }
        response = self.client.post("/api/articles/", payload, format="json")
        self.assertEqual(response.status_code, 201)

    def test_reader_cannot_create_article(self):
        """Readers are forbidden from creating articles."""
        self._auth(self.reader)
        payload = {"title": "Nope", "content": "Readers cannot post."}
        response = self.client.post("/api/articles/", payload, format="json")
        self.assertEqual(response.status_code, 403)

    @patch("newsroom.services.requests.post")
    @patch("newsroom.services.send_mail")
    def test_editor_can_approve_and_delete(self, send_mail_mock, x_post_mock):
        """Editors can approve articles and delete them afterwards."""
        self._auth(self.editor)
        approve = self.client.post(f"/api/articles/{self.pending_article.id}/approve/")
        self.assertEqual(approve.status_code, 200)
        self.pending_article.refresh_from_db()
        self.assertTrue(self.pending_article.approved)
        self.assertTrue(send_mail_mock.called)
        self.assertTrue(x_post_mock.called)

        delete = self.client.delete(f"/api/articles/{self.pending_article.id}/")
        self.assertEqual(delete.status_code, 204)

    def test_newsletter_behaves_by_role(self):
        """Journalists can create newsletters; readers cannot update them."""
        self._auth(self.journalist)
        payload = {
            "title": "Weekly Roundup",
            "description": "Highlights",
            "articles": [self.approved_from_subscribed.id],
        }
        create_response = self.client.post("/api/newsletters/", payload, format="json")
        self.assertEqual(create_response.status_code, 201)
        newsletter_id = create_response.json()["id"]

        self._auth(self.reader)
        update_response = self.client.put(
            f"/api/newsletters/{newsletter_id}/",
            {
                "title": "Edited title",
                "description": "Changed",
                "articles": [self.approved_from_journalist.id],
            },
            format="json",
        )
        self.assertEqual(update_response.status_code, 403)

        list_response = self.client.get("/api/newsletters/")
        self.assertEqual(list_response.status_code, 200)
        self.assertEqual(len(list_response.json()), 1)

    def test_newsletter_rejects_unapproved_articles(self):
        """Creating a newsletter with an unapproved article must fail."""
        self._auth(self.journalist)
        payload = {
            "title": "Invalid Roundup",
            "description": "Includes pending article",
            "articles": [self.pending_article.id],
        }
        response = self.client.post("/api/newsletters/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_token_login_endpoint(self):
        """Token login returns a token for valid credentials."""
        response = self.client.post(
            "/api/login/",
            {"username": "reader1", "password": "testpass123"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.json())

    def test_reader_can_subscribe_and_unsubscribe_via_api(self):
        """Readers can create and delete individual subscriptions."""
        self._auth(self.reader)
        self.reader.journalist_subscriptions.clear()
        self.reader.publisher_subscriptions.clear()

        create_journalist = self.client.post(
            f"/api/subscriptions/journalists/{self.other_journalist.id}/"
        )
        self.assertEqual(create_journalist.status_code, 201)
        self.assertTrue(
            self.reader.journalist_subscriptions.filter(
                pk=self.other_journalist.id
            ).exists()
        )

        create_publisher = self.client.post(
            f"/api/subscriptions/publishers/{self.publisher.id}/"
        )
        self.assertEqual(create_publisher.status_code, 201)
        self.assertTrue(
            self.reader.publisher_subscriptions.filter(pk=self.publisher.id).exists()
        )

        listing = self.client.get("/api/subscriptions/")
        self.assertEqual(listing.status_code, 200)
        payload = listing.json()
        self.assertEqual(
            {item["id"] for item in payload["journalists"]},
            {self.other_journalist.id},
        )
        self.assertEqual(
            {item["id"] for item in payload["publishers"]},
            {self.publisher.id},
        )

        delete_journalist = self.client.delete(
            f"/api/subscriptions/journalists/{self.other_journalist.id}/"
        )
        self.assertEqual(delete_journalist.status_code, 200)
        self.assertFalse(
            self.reader.journalist_subscriptions.filter(
                pk=self.other_journalist.id
            ).exists()
        )

    def test_reader_can_update_and_clear_subscriptions(self):
        """Readers can replace or clear all subscriptions via PUT/DELETE."""
        self._auth(self.reader)
        update = self.client.put(
            "/api/subscriptions/",
            {
                "journalist_ids": [self.other_journalist.id],
                "publisher_ids": [],
            },
            format="json",
        )
        self.assertEqual(update.status_code, 200)
        self.assertEqual(
            list(
                self.reader.journalist_subscriptions.values_list("id", flat=True)
            ),
            [self.other_journalist.id],
        )
        self.assertEqual(self.reader.publisher_subscriptions.count(), 0)

        clear = self.client.delete("/api/subscriptions/")
        self.assertEqual(clear.status_code, 200)
        self.assertEqual(self.reader.journalist_subscriptions.count(), 0)
        self.assertEqual(self.reader.publisher_subscriptions.count(), 0)

    def test_non_reader_cannot_manage_subscriptions(self):
        """Editors and journalists are forbidden from subscription endpoints."""
        self._auth(self.editor)
        response = self.client.post(
            f"/api/subscriptions/journalists/{self.journalist.id}/"
        )
        self.assertEqual(response.status_code, 403)

        self._auth(self.journalist)
        response = self.client.get("/api/subscriptions/")
        self.assertEqual(response.status_code, 403)

    @patch("newsroom.services.requests.post")
    @patch("newsroom.services.send_mail")
    def test_approval_emails_subscribed_readers(self, send_mail_mock, x_post_mock):
        """Approving an article emails readers subscribed to its source."""
        self._auth(self.editor)
        response = self.client.post(
            f"/api/articles/{self.pending_article.id}/approve/"
        )
        self.assertEqual(response.status_code, 200)
        send_mail_mock.assert_called_once()
        _, kwargs = send_mail_mock.call_args
        self.assertIn(self.reader.email, kwargs["recipient_list"])
        self.assertIn("Pending Review", kwargs["subject"])
        x_post_mock.assert_called_once()


class ModelRelationTests(TestCase):
    """Validate article ownership XOR rules."""

    def test_article_requires_author_or_publisher(self):
        """Articles must belong to exactly one of author or publisher."""
        journalist = User.objects.create_user(
            username="j1",
            password="pass1234",
            role=User.ROLE_JOURNALIST,
            email="j1@example.com",
        )
        publisher = Publisher.objects.create(name="N1")
        ok_author = Article(
            title="A",
            content="B",
            author=journalist,
        )
        ok_author.full_clean()
        ok_publisher = Article(
            title="C",
            content="D",
            publisher=publisher,
        )
        ok_publisher.full_clean()

        both = Article(
            title="E",
            content="F",
            author=journalist,
            publisher=publisher,
        )
        with self.assertRaises(Exception):
            both.full_clean()


class RegistrationWebTests(TestCase):
    """Cover public registration and unique-email enforcement."""

    def setUp(self):
        """Create an HTTP client for registration form tests."""
        self.client = Client()

    def test_register_page_renders(self):
        """The registration page is publicly reachable."""
        response = self.client.get("/register/")
        self.assertEqual(response.status_code, 200)

    def test_register_creates_user_with_unique_email(self):
        """A successful registration logs the user in."""
        response = self.client.post(
            "/register/",
            {
                "username": "newreader",
                "email": "newreader@example.com",
                "role": User.ROLE_READER,
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(email="newreader@example.com").exists())

    def test_register_rejects_duplicate_email(self):
        """Registration fails when the email is already taken."""
        User.objects.create_user(
            username="existing",
            password="ComplexPass123!",
            role=User.ROLE_READER,
            email="taken@example.com",
        )
        response = self.client.post(
            "/register/",
            {
                "username": "another",
                "email": "taken@example.com",
                "role": User.ROLE_READER,
                "password1": "ComplexPass123!",
                "password2": "ComplexPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "email already exists", status_code=200)

    def test_anonymous_nav_hides_editor_links(self):
        """Unauthenticated users do not see Articles or Review Queue links."""
        response = self.client.get("/login/")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Review Queue")
        self.assertContains(response, "Register")


class WebWorkflowTests(TestCase):
    """Cover HTML article, newsletter, and password-reset workflows."""

    def setUp(self):
        """Create role users for web interface tests."""
        self.client = Client()
        self.journalist = User.objects.create_user(
            username="webjourno",
            password="ComplexPass123!",
            role=User.ROLE_JOURNALIST,
            email="webjourno@example.com",
        )
        self.editor = User.objects.create_user(
            username="webeditor",
            password="ComplexPass123!",
            role=User.ROLE_EDITOR,
            email="webeditor@example.com",
        )
        self.reader = User.objects.create_user(
            username="webreader",
            password="ComplexPass123!",
            role=User.ROLE_READER,
            email="webreader@example.com",
        )
        self.publisher = Publisher.objects.create(name="Web Daily")

    def test_journalist_can_create_article_via_web(self):
        """Submitting the article form persists a pending article."""
        self.client.login(username="webjourno", password="ComplexPass123!")
        response = self.client.post(
            "/articles/create/",
            {"title": "Breaking Story", "content": "Full body text."},
        )
        self.assertEqual(response.status_code, 302)
        article = Article.objects.get(title="Breaking Story")
        self.assertEqual(article.author, self.journalist)
        self.assertFalse(article.approved)

    def test_created_article_appears_in_editor_queue(self):
        """Pending journalist submissions show up in the review queue."""
        Article.objects.create(
            title="Needs Review",
            content="Body",
            author=self.journalist,
            approved=False,
        )
        self.client.login(username="webeditor", password="ComplexPass123!")
        response = self.client.get("/editor/pending/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Needs Review")

    def test_journalist_can_edit_and_delete_own_article(self):
        """Journalists may update and remove their own articles."""
        article = Article.objects.create(
            title="Draft",
            content="Body",
            author=self.journalist,
            approved=False,
        )
        self.client.login(username="webjourno", password="ComplexPass123!")
        edit = self.client.post(
            f"/articles/{article.pk}/edit/",
            {"title": "Updated Draft", "content": "Revised body"},
        )
        self.assertEqual(edit.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.title, "Updated Draft")

        delete = self.client.post(f"/articles/{article.pk}/delete/")
        self.assertEqual(delete.status_code, 302)
        self.assertFalse(Article.objects.filter(pk=article.pk).exists())

    def test_reader_can_view_newsletters(self):
        """Readers can open the newsletter list and detail pages."""
        newsletter = Newsletter.objects.create(
            title="Weekend Briefing",
            description="Highlights",
            author=self.journalist,
        )
        self.client.login(username="webreader", password="ComplexPass123!")
        listing = self.client.get("/newsletters/")
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, "Weekend Briefing")

        detail = self.client.get(f"/newsletters/{newsletter.pk}/")
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Highlights")

    def test_editor_can_edit_and_delete_newsletter(self):
        """Editors can update and delete newsletters from the web UI."""
        newsletter = Newsletter.objects.create(
            title="Staff Letter",
            description="Old",
            author=self.journalist,
        )
        self.client.login(username="webeditor", password="ComplexPass123!")
        edit = self.client.post(
            f"/newsletters/{newsletter.pk}/edit/",
            {"title": "Staff Letter Updated", "description": "New", "articles": []},
        )
        self.assertEqual(edit.status_code, 302)
        newsletter.refresh_from_db()
        self.assertEqual(newsletter.title, "Staff Letter Updated")

        delete = self.client.post(f"/newsletters/{newsletter.pk}/delete/")
        self.assertEqual(delete.status_code, 302)
        self.assertFalse(Newsletter.objects.filter(pk=newsletter.pk).exists())

    def test_password_reset_pages_are_available(self):
        """Password reset form and done pages are reachable."""
        form_page = self.client.get("/password-reset/")
        self.assertEqual(form_page.status_code, 200)
        self.assertContains(form_page, "Reset password")

        submitted = self.client.post(
            "/password-reset/",
            {"email": "webreader@example.com"},
        )
        self.assertEqual(submitted.status_code, 302)
        done = self.client.get("/password-reset/done/")
        self.assertEqual(done.status_code, 200)

    def test_reader_can_subscribe_via_web(self):
        """Readers can subscribe and unsubscribe from the subscriptions page."""
        self.client.login(username="webreader", password="ComplexPass123!")
        page = self.client.get("/subscriptions/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Manage Subscriptions")
        self.assertContains(page, self.journalist.username)
        self.assertContains(page, self.publisher.name)

        subscribe = self.client.post(
            f"/subscriptions/journalists/{self.journalist.pk}/subscribe/"
        )
        self.assertEqual(subscribe.status_code, 302)
        self.assertTrue(
            self.reader.journalist_subscriptions.filter(pk=self.journalist.pk).exists()
        )

        subscribe_pub = self.client.post(
            f"/subscriptions/publishers/{self.publisher.pk}/subscribe/"
        )
        self.assertEqual(subscribe_pub.status_code, 302)
        self.assertTrue(
            self.reader.publisher_subscriptions.filter(pk=self.publisher.pk).exists()
        )

        feed = self.client.get("/subscriptions/feed/")
        self.assertEqual(feed.status_code, 200)

        unsubscribe = self.client.post(
            f"/subscriptions/journalists/{self.journalist.pk}/unsubscribe/"
        )
        self.assertEqual(unsubscribe.status_code, 302)
        self.assertFalse(
            self.reader.journalist_subscriptions.filter(pk=self.journalist.pk).exists()
        )

    def test_non_reader_cannot_open_subscriptions_page(self):
        """Journalists are redirected away from the subscriptions manager."""
        self.client.login(username="webjourno", password="ComplexPass123!")
        response = self.client.get("/subscriptions/")
        self.assertEqual(response.status_code, 302)
