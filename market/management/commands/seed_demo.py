import json
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from market.models import Category, Listing, Profile

CATEGORIES = [
    ("Books", "books"),
    ("Electronics", "electronics"),
    ("Home", "home"),
    ("Music", "music"),
    ("Outdoors", "outdoors"),
]

DEMO_USERS = [
    ("mira@example.test", "Mira", "Gurugram", "Photographer and design enthusiast. Avid traveler."),
    ("arjun@example.test", "Arjun", "New Delhi", "Audio engineer and modular synth maker."),
    ("ananya@example.test", "Ananya", "Bengaluru", "Archivist, book collector, and interior restorer."),
    ("rohan@example.test", "Rohan", "Mumbai", "Vintage analog gear purist and cycle tourer."),
]


class Command(BaseCommand):
    help = "Create demo categories, verified members, and 28 curated realistic inventory listings."

    @transaction.atomic
    def handle(self, *args, **options):
        if settings.ON_RENDER or not settings.DEBUG:
            raise CommandError("Demo data is only available in development mode.")
        # 1. Ensure categories exist
        for cat_name, cat_slug in CATEGORIES:
            Category.objects.get_or_create(name=cat_name, defaults={"slug": cat_slug})

        # 2. Ensure demo users exist
        user_map = {}
        for email, name, location, bio in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=email,
                defaults={"email": email, "first_name": name}
            )
            if created:
                user.set_password("SwapDemo!253")
                user.save()
            Profile.objects.get_or_create(
                user=user,
                defaults={"location": location, "bio": bio}
            )
            user_map[email] = user

        # Fallback default user
        default_user = user_map["mira@example.test"]

        # 3. Seed listings from fixtures_items.json
        fixtures_file = Path(__file__).resolve().parent.parent.parent / "fixtures_items.json"
        if fixtures_file.exists():
            with open(fixtures_file, "r", encoding="utf-8") as f:
                items_data = json.load(f)

            count = 0
            for item in items_data:
                owner = user_map.get(item.get("owner"), default_user)
                category = Category.objects.get(name=item["category"])
                listing, created = Listing.objects.get_or_create(
                    title=item["title"],
                    defaults={
                        "owner": owner,
                        "category": category,
                        "description": item["description"],
                        "brand": item.get("brand", ""),
                        "condition": item.get("condition", "Good"),
                        "value": item["value"],
                        "location": item["location"],
                        "wanted": item["wanted"],
                        "acquired": item.get("acquired", "Purchased 2023 · Original Owner"),
                        "includes": item.get("includes", "Original box and accessories"),
                        "warranty": item.get("warranty", "Tested & Verified Working"),
                        "artwork": item["artwork"],
                        "state": "active",
                    }
                )
                if created:
                    count += 1
            self.stdout.write(self.style.SUCCESS(f"Seeded {count} new listings (total listings now: {Listing.objects.count()})."))

        # 4. Moderator group
        group, _ = Group.objects.get_or_create(name="Moderators")
        group.permissions.add(*Permission.objects.filter(
            content_type__app_label="market",
            codename__in=["view_dispute", "change_dispute", "view_listing", "change_listing", "view_profile"]
        ))
        self.stdout.write(self.style.SUCCESS("Demo marketplace ready. Accounts and inventory synchronized."))
