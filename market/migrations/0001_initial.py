# Initial schema for SwapSphere.
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import migrations, models

USER = settings.AUTH_USER_MODEL
SCORES = [MinValueValidator(1), MaxValueValidator(5)]
STATES = [(s, s.title()) for s in ('draft', 'active', 'reserved', 'exchanged', 'archived')]
CONDITIONS = [(s, s) for s in ('Like new', 'Good', 'Fair')]
STAGES = [(s, s.title()) for s in ('pending', 'accepted', 'declined', 'withdrawn', 'completed', 'unavailable')]


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(
            name="Profile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user", models.OneToOneField(USER, on_delete=models.CASCADE)),
                ("bio", models.TextField(blank=True)),
                ("location", models.CharField(max_length=100, blank=True)),
                ("preferences", models.CharField(max_length=200, blank=True)),
                ("photo", models.ImageField(upload_to='profiles/', blank=True)),
            ],
        ),
        migrations.CreateModel(
            name="Category",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, unique=True)),
                ("slug", models.SlugField(unique=True)),
            ],
        ),
        migrations.CreateModel(
            name="Listing",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("owner", models.ForeignKey(USER, on_delete=models.CASCADE)),
                ("category", models.ForeignKey('market.category', on_delete=models.PROTECT)),
                ("title", models.CharField(max_length=100)),
                ("description", models.TextField()),
                ("brand", models.CharField(max_length=80, blank=True)),
                ("condition", models.CharField(max_length=20, choices=CONDITIONS)),
                ("value", models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])),
                ("location", models.CharField(max_length=100)),
                ("wanted", models.CharField(max_length=180)),
                ("state", models.CharField(max_length=12, choices=STATES, default='active')),
                ("image", models.ImageField(upload_to='items/', blank=True)),
                ("extra_image", models.ImageField(upload_to='items/', blank=True)),
                ("artwork", models.CharField(max_length=80, blank=True)),
                ("created", models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.CreateModel(
            name="Saved",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user", models.ForeignKey(USER, on_delete=models.CASCADE)),
                ("listing", models.ForeignKey('market.listing', on_delete=models.CASCADE)),
                ("note", models.CharField(max_length=200, blank=True)),
            ],
            options={"unique_together": {('user', 'listing')}},
        ),
        migrations.CreateModel(
            name="Exchange",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("target", models.ForeignKey('market.listing', on_delete=models.PROTECT)),
                ("requester", models.ForeignKey(USER, on_delete=models.PROTECT)),
                ("status", models.CharField(max_length=20, choices=STAGES, default='pending')),
                ("owner_confirmed", models.BooleanField(default=False)),
                ("requester_confirmed", models.BooleanField(default=False)),
            ],
        ),
        migrations.CreateModel(
            name="Proposal",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("exchange", models.ForeignKey('market.exchange', on_delete=models.CASCADE, related_name='proposals')),
                ("author", models.ForeignKey(USER, on_delete=models.PROTECT)),
                ("items", models.ManyToManyField('market.listing', related_name='proposed_in')),
                ("cash", models.DecimalField(max_digits=9, decimal_places=2, default=0, validators=[MinValueValidator(0)])),
                ("payer", models.CharField(max_length=12, choices=[('requester', 'Requester'), ('owner', 'Listing owner')], default='requester')),
                ("terms", models.CharField(max_length=500)),
                ("method", models.CharField(max_length=20, choices=[('Meet in person', 'Meet in person'), ('Delivery', 'Delivery')])),
                ("handover", models.CharField(max_length=250)),
                ("created", models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.CreateModel(
            name="Message",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("exchange", models.ForeignKey('market.exchange', on_delete=models.CASCADE, related_name='messages')),
                ("author", models.ForeignKey(USER, on_delete=models.CASCADE)),
                ("body", models.CharField(max_length=1000)),
                ("created", models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.CreateModel(
            name="Review",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("exchange", models.ForeignKey('market.exchange', on_delete=models.CASCADE, related_name='reviews')),
                ("author", models.ForeignKey(USER, on_delete=models.CASCADE, related_name='reviews_given')),
                ("recipient", models.ForeignKey(USER, on_delete=models.CASCADE, related_name='feedback')),
                ("overall", models.PositiveSmallIntegerField(validators=SCORES)),
                ("communication", models.PositiveSmallIntegerField(validators=SCORES)),
                ("accuracy", models.PositiveSmallIntegerField(validators=SCORES)),
                ("comment", models.CharField(max_length=400, blank=True)),
            ],
            options={"unique_together": {('exchange', 'author')}},
        ),
        migrations.CreateModel(
            name="Dispute",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("author", models.ForeignKey(USER, on_delete=models.CASCADE, related_name='reports_filed')),
                ("member", models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL)),
                ("listing", models.ForeignKey('market.listing', null=True, blank=True, on_delete=models.SET_NULL)),
                ("exchange", models.ForeignKey('market.exchange', null=True, blank=True, on_delete=models.SET_NULL)),
                ("description", models.TextField()),
                ("evidence", models.ImageField(upload_to='evidence/', blank=True)),
                ("status", models.CharField(max_length=20, choices=[('open', 'Open'), ('reviewing', 'Reviewing'), ('resolved', 'Resolved')], default='open')),
            ],
        ),
        migrations.CreateModel(
            name="Notice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user", models.ForeignKey(USER, on_delete=models.CASCADE)),
                ("exchange", models.ForeignKey('market.exchange', null=True, blank=True, on_delete=models.CASCADE)),
                ("text", models.CharField(max_length=250)),
                ("created", models.DateTimeField(auto_now_add=True)),
            ],
        ),
    ]
