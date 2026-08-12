# Generated manually for unique email and publisher affiliation.

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    """Add unique email constraint and affiliated publisher field."""

    dependencies = [
        ("newsroom", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="customuser",
            name="email",
            field=models.EmailField(max_length=254, unique=True),
        ),
        migrations.AddField(
            model_name="customuser",
            name="affiliated_publisher",
            field=models.ForeignKey(
                blank=True,
                help_text="Publisher that employs this editor or journalist.",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="staff_members",
                to="newsroom.publisher",
            ),
        ),
        migrations.AlterField(
            model_name="newsletter",
            name="articles",
            field=models.ManyToManyField(
                blank=True,
                limit_choices_to={"approved": True},
                related_name="newsletters",
                to="newsroom.article",
            ),
        ),
    ]
