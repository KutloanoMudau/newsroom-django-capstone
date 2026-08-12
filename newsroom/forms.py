"""HTML forms used by the newsroom web interface.

Forms wrap model validation for article approval, registration (including
optional publisher affiliation), newsletters, and publisher staff assignment.
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError

from .models import Article, CustomUser, Newsletter, Publisher


class ArticleApprovalForm(forms.ModelForm):
    """Form for editors to review, edit, and approve a pending article."""

    class Meta:
        model = Article
        fields = ["title", "content", "approved"]
        widgets = {
            "content": forms.Textarea(attrs={"rows": 10, "class": "form-control"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "approved": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class ArticleForm(forms.ModelForm):
    """Form for journalists to create or edit an article.

    Ownership (author / publisher XOR) is set on the instance before
    validation so ModelForm.full_clean does not reject a blank owner.
    """

    class Meta:
        model = Article
        fields = ["title", "content"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "content": forms.Textarea(attrs={"rows": 10, "class": "form-control"}),
        }

    def __init__(self, *args, author=None, publisher=None, **kwargs):
        """Bind optional ownership so model XOR validation can succeed.

        Args:
            author: Journalist user who owns the article, if any.
            publisher: Publisher that owns the article, if any.
        """
        super().__init__(*args, **kwargs)
        if author is not None:
            self.instance.author = author
            self.instance.publisher = None
        elif publisher is not None:
            self.instance.publisher = publisher
            self.instance.author = None


class RegistrationForm(UserCreationForm):
    """Public registration form with unique email and optional publisher setup."""

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=CustomUser.ROLE_CHOICES)
    existing_publisher = forms.ModelChoiceField(
        queryset=Publisher.objects.all(),
        required=False,
        empty_label="— Select existing publisher (optional) —",
        help_text="Editors and journalists may join an existing publisher.",
    )
    new_publisher_name = forms.CharField(
        max_length=150,
        required=False,
        help_text="Or create a new publisher during registration.",
    )
    new_publisher_description = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 2}),
        required=False,
    )

    class Meta:
        model = CustomUser
        fields = [
            "username",
            "email",
            "role",
            "password1",
            "password2",
            "existing_publisher",
            "new_publisher_name",
            "new_publisher_description",
        ]

    def __init__(self, *args, **kwargs):
        """Apply Bootstrap-friendly widget classes to all visible fields."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{css} form-control".strip()

    def clean_email(self):
        """Ensure the submitted email is unique (case-insensitive)."""
        email = self.cleaned_data["email"].strip().lower()
        if CustomUser.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean(self):
        """Validate publisher fields based on the selected role."""
        cleaned = super().clean()
        role = cleaned.get("role")
        existing = cleaned.get("existing_publisher")
        new_name = (cleaned.get("new_publisher_name") or "").strip()

        if existing and new_name:
            raise ValidationError(
                "Choose either an existing publisher or create a new one, not both."
            )

        if role == CustomUser.ROLE_READER and (existing or new_name):
            raise ValidationError("Readers cannot affiliate with a publisher.")

        if new_name and Publisher.objects.filter(name__iexact=new_name).exists():
            raise ValidationError("A publisher with that name already exists.")

        return cleaned

    def save(self, commit=True):
        """Create the user and optionally create/join a publisher.

        Args:
            commit: Whether to persist the user immediately.

        Returns:
            The newly created CustomUser instance.
        """
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.role = self.cleaned_data["role"]

        publisher = self.cleaned_data.get("existing_publisher")
        new_name = (self.cleaned_data.get("new_publisher_name") or "").strip()
        if new_name:
            publisher = Publisher.objects.create(
                name=new_name,
                description=self.cleaned_data.get("new_publisher_description") or "",
            )

        if publisher and user.role in (
            CustomUser.ROLE_EDITOR,
            CustomUser.ROLE_JOURNALIST,
        ):
            user.affiliated_publisher = publisher

        if commit:
            user.save()
        return user


class PublisherForm(forms.ModelForm):
    """Form for editors to create a new publisher organisation."""

    class Meta:
        model = Publisher
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }


class AssignPublisherStaffForm(forms.Form):
    """Form for editors to assign editors/journalists to a publisher."""

    publisher = forms.ModelChoiceField(queryset=Publisher.objects.all())
    staff_member = forms.ModelChoiceField(
        queryset=CustomUser.objects.filter(
            role__in=[CustomUser.ROLE_EDITOR, CustomUser.ROLE_JOURNALIST]
        ),
        help_text="Select an editor or journalist to affiliate with the publisher.",
    )

    def __init__(self, *args, **kwargs):
        """Apply Bootstrap-friendly widget classes."""
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{css} form-control".strip()

    def save(self):
        """Persist the staff affiliation and return the updated user."""
        user = self.cleaned_data["staff_member"]
        user.affiliated_publisher = self.cleaned_data["publisher"]
        user.save(update_fields=["affiliated_publisher"])
        return user


class NewsletterForm(forms.ModelForm):
    """Form for creating or editing newsletters from approved articles only."""

    articles = forms.ModelMultipleChoiceField(
        queryset=Article.objects.filter(approved=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Only approved articles can be included.",
    )

    class Meta:
        model = Newsletter
        fields = ["title", "description", "articles"]
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        }
