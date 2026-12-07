from django.db import migrations
from django.utils.text import slugify


def create_categories(apps, schema_editor):
    category = apps.get_model("market", "Category")
    for name in ("Electronics", "Home", "Books", "Outdoors", "Music"):
        category.objects.using(schema_editor.connection.alias).get_or_create(slug=slugify(name), defaults={"name": name})


class Migration(migrations.Migration):
    dependencies = [("market", "0001_initial")]
    operations = [migrations.RunPython(create_categories, migrations.RunPython.noop)]
