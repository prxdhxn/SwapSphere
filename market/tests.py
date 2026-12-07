from io import BytesIO
from tempfile import TemporaryDirectory

from PIL import Image

from django.contrib.auth.models import Permission, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from .models import Category, Dispute, Exchange, Listing, Notice, Profile, Saved


class MarketplaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a, cls.b, cls.c = [User.objects.create_user(username=n+"@example.test", first_name=n, password="ClassDemo!253") for n in ("Ada","Ben","Kim")]
        category = Category.objects.get(slug="books")
        cls.target, cls.book, cls.extra, cls.other = [
            Listing.objects.create(owner=u, category=category, title=t, description=t, condition="Good", value=100,
                                   location="Delhi", wanted="Books") for u,t in ((cls.b,"Atlas"),(cls.a,"Novel"),(cls.a,"Poems"),(cls.c,"Maps"))]

    def propose(self, user=None, items=None):
        self.client.force_login(user or self.a)
        response = self.client.post(reverse("offer", args=[self.target.pk]), self.payload(items))
        self.assertEqual(response.status_code, 302)
        return Exchange.objects.latest("pk")

    def payload(self, items=None):
        return {"items":items or [self.book.pk, self.extra.pk], "cash":"50", "payer":"requester",
                "terms":"Clean copies", "method":"Meet in person", "handover":"Library at noon"}

    def act(self, swap, action, **data):
        return self.client.post(reverse("exchange", args=[swap.pk]), {"action":action, "version":swap.proposals.latest("pk").pk, **data})

    def test_negotiation_handover_and_feedback(self):
        competing = self.propose(self.c, [self.other.pk])
        s = self.propose()
        first = s.proposals.latest("pk").pk
        self.client.force_login(self.b)
        self.act(s,"counter", **self.payload([self.book.pk]))
        self.assertEqual(s.proposals.count(),2)
        self.client.force_login(self.a)
        self.act(s,"accept",version=first)
        s.refresh_from_db()
        self.assertEqual(s.status,"pending")
        self.act(s,"accept")
        competing.refresh_from_db()
        self.assertEqual(competing.status,"unavailable")
        self.assertEqual(Listing.objects.filter(state="reserved").count(),2)
        self.act(s,"confirm")
        self.act(s,"confirm")
        self.assertFalse(Listing.objects.filter(state="exchanged").exists())
        self.client.force_login(self.b)
        self.act(s,"confirm")
        self.assertEqual(Listing.objects.filter(state="exchanged").count(),2)
        self.act(s,"review",overall=5,accuracy=5,communication=4,comment="Great swap")
        self.assertEqual(self.a.feedback.count(),1)
        self.assertEqual(self.act(s,"review",overall=5,accuracy=5,communication=5).status_code,403)

    def test_access_and_validation(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code,302)
        s=self.propose()
        self.assertEqual(self.act(s,"accept").status_code,403)
        self.client.force_login(self.c)
        self.assertEqual(self.client.get(reverse("exchange",args=[s.pk])).status_code,404)
        self.assertEqual(self.client.get(reverse("edit",args=[self.target.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse("offer",args=[self.target.pk]),self.payload()).status_code,200)
        self.assertEqual(Exchange.objects.count(),1)

    def test_pages_notifications_and_messages(self):
        s=self.propose()
        self.act(s,"message",body="See you at noon")
        self.assertEqual(s.messages.count(),1)
        self.assertTrue(Notice.objects.filter(user=self.b,text__startswith="New message").exists())
        for name,args in [("home",[]),("dashboard",[]),("exchange",[s.pk]),("member",[self.a.pk]),("new",[]),("listing",[self.target.pk]),("profile_edit",[])]:
            self.assertEqual(self.client.get(reverse(name,args=args)).status_code,200)

    def test_profiles_show_offers_only_to_their_participants(self):
        swap = self.propose()
        exchange_url = reverse("exchange", args=[swap.pk])
        owner_url = reverse("member", args=[self.b.pk])
        sender_url = reverse("member", args=[self.a.pk])
        self.assertContains(self.client.get(owner_url), "Sent offer")
        self.assertContains(self.client.get(owner_url), f'href="{exchange_url}"')

        self.client.force_login(self.b)
        self.assertContains(self.client.get(owner_url), "Received offer")
        self.assertContains(self.client.get(sender_url), f'href="{exchange_url}"')

        self.assertNotContains(Client().get(owner_url), f'href="{exchange_url}"')
        self.client.force_login(self.c)
        self.assertNotContains(self.client.get(owner_url), f'href="{exchange_url}"')
        self.assertContains(self.client.get(reverse("member", args=[self.c.pk])), "You have no open trade offers.")

    def test_open_offer_replaces_send_action_and_blocks_duplicate_posts(self):
        swap = self.propose()
        offer_url = reverse("offer", args=[self.target.pk])
        exchange_url = reverse("exchange", args=[swap.pk])
        self.assertRedirects(self.client.get(offer_url), exchange_url)
        self.assertRedirects(self.client.post(offer_url, self.payload()), exchange_url)
        self.assertEqual(Exchange.objects.filter(requester=self.a, target=self.target).count(), 1)
        self.assertEqual(Notice.objects.filter(exchange=swap, user=self.b).count(), 1)

        detail = self.client.get(reverse("listing", args=[self.target.pk]))
        self.assertContains(detail, "View sent offer")
        self.assertNotContains(detail, f'href="{offer_url}"')
        self.assertContains(self.client.get(reverse("marketplace")), f'"offerUrl": "{exchange_url}"')

        self.act(swap, "withdraw")
        self.assertContains(self.client.get(offer_url), "Send offer")
        self.assertEqual(self.client.post(offer_url, self.payload()).status_code, 302)
        self.assertEqual(Exchange.objects.filter(requester=self.a, target=self.target).count(), 2)

    def test_offer_form_explains_missing_offered_item(self):
        self.client.force_login(self.a)
        url = reverse("offer", args=[self.target.pk])
        missing_items = self.payload()
        del missing_items["items"]
        response = self.client.post(url, missing_items)
        self.assertContains(response, "Your offer was not sent.")
        self.assertContains(response, "Select at least one active listing to offer.")
        self.assertEqual(Exchange.objects.count(), 0)

        Listing.objects.filter(owner=self.a).update(state="draft")
        page = self.client.get(url)
        self.assertContains(page, "Publish an item of your own")
        self.assertNotContains(page, "Send offer")
        self.assertContains(page, reverse("new"))

    def test_trade_offer_notification_reaches_only_recipient(self):
        summary = reverse("notification_summary")
        recipient = Client()
        self.assertEqual(recipient.get(summary).status_code, 302)
        recipient.force_login(self.b)
        self.assertEqual(recipient.get(summary).json(), {"latest": None})

        swap = self.propose()
        offer_notice = "Ada sent you a trade offer for Atlas."
        response = recipient.get(summary)
        self.assertEqual(response.json(), {"latest": offer_notice})
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.assertEqual(self.client.get(summary).json(), {"latest": None})
        stranger = Client()
        stranger.force_login(self.c)
        self.assertEqual(stranger.get(summary).json(), {"latest": None})

        dashboard = recipient.get(reverse("dashboard"))
        exchange_url = reverse("exchange", args=[swap.pk])
        self.assertContains(dashboard, f'{exchange_url}"')
        self.assertContains(dashboard, offer_notice)
        self.assertContains(recipient.get(exchange_url), "Clean copies")
        self.assertEqual(recipient.get(summary).json(), {"latest": None})

        recipient.post(exchange_url, {
            "action": "counter", "version": swap.proposals.latest("pk").pk, **self.payload(),
        })
        self.assertEqual(self.client.get(summary).json(), {
            "latest": "Ben sent you a counter-offer for Atlas.",
        })
        self.assertEqual(recipient.get(summary).json(), {"latest": None})

    def test_wishlist_session_and_cookie(self):
        self.client.force_login(self.a)
        self.client.get(reverse("listing",args=[self.target.pk]))
        self.assertIn(self.target.pk,self.client.session["recent"])
        response=self.client.get(reverse("category",args=["books"]),{"sort":"value","q":"Atlas"})
        self.assertEqual(response.cookies["market_order"].value,"value")
        self.assertContains(response,"Atlas")
        self.client.post(reverse("save",args=[self.target.pk]),{"note":"Gift idea"})
        self.assertEqual(Saved.objects.get().note,"Gift idea")

    def test_csrf_and_404(self):
        browser=Client(enforce_csrf_checks=True)
        browser.force_login(self.a)
        self.assertEqual(browser.post(reverse("save",args=[self.target.pk]),{}).status_code,403)
        with override_settings(DEBUG=False):
            self.assertContains(self.client.get("/missing/"),"Page unavailable",status_code=404)

    def test_email_auth(self):
        response=self.client.post(reverse("signup"),{"first_name":"Lee","email":"LEE@example.test",
            "password1":"DemoCactus!319","password2":"DemoCactus!319"})
        self.assertRedirects(response,reverse("profile_edit"))
        self.assertTrue(Profile.objects.filter(user__username="lee@example.test").exists())
        self.client.post(reverse("logout"))
        self.assertRedirects(self.client.post(reverse("login"),{"username":"LEE@example.test","password":"DemoCactus!319"}),reverse("dashboard"))


    def test_handover_map_uses_latest_meeting_location(self):
        self.client.force_login(self.a)
        self.client.post(reverse("offer", args=[self.target.pk]), {
            **self.payload(), "meeting_location": "Central Library, Delhi",
        })
        swap = Exchange.objects.get()
        url = reverse("exchange", args=[swap.pk])
        self.assertContains(self.client.get(url), "destination=Central%20Library%2C%20Delhi")

        self.client.force_login(self.b)
        self.act(swap, "counter", **{
            **self.payload(), "meeting_location": "City Park / Gate 2, Noida",
            "handover": "Meet at 3 & bring the charger",
        })
        response = self.client.get(url)
        self.assertContains(response, "destination=City%20Park%20%2F%20Gate%202%2C%20Noida")
        self.assertContains(response, "Meet at 3 &amp; bring the charger")
        self.assertNotContains(response, "destination=Central%20Library")

        self.client.force_login(self.a)
        self.act(swap, "accept")
        response = self.client.get(url)
        self.assertContains(response, "SwapSphere records the agreed amount.")
        self.assertNotContains(response, "Card number")
        self.act(swap, "confirm")
        self.assertContains(self.client.get(url), "Waiting for the other participant.")

        self.client.force_login(self.c)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_uploads_and_report_permissions_with_debug_off(self):
        def upload(name):
            return SimpleUploadedFile(name, photo_bytes, content_type="image/png")

        thumbnail = BytesIO()
        Image.new("RGB", (2, 2)).save(thumbnail, format="PNG")
        photo_bytes = thumbnail.getvalue()
        with TemporaryDirectory() as directory, override_settings(DEBUG=False, MEDIA_ROOT=directory):
            self.client.force_login(self.a)
            self.assertRedirects(self.client.post(reverse("profile_edit"), {
                "photo": upload("profile.png"), "location": "South Delhi",
            }), reverse("member", args=[self.a.pk]))
            profile = Profile.objects.get(user=self.a)
            response = Client().get(profile.photo.url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertEqual(b"".join(response.streaming_content), photo_bytes)

            form = {"title": "Private book", "category": self.book.category_id, "description": "A book",
                    "condition": "Good", "value": 100, "location": "South Delhi", "wanted": "Atlas"}
            self.assertEqual(self.client.post(reverse("new"), {
                **form, "image": upload("cover.png"), "extra_image": upload("extra.png"), "state": "draft",
            }).status_code, 302)
            draft = Listing.objects.get(title="Private book")
            public = Client()
            self.assertEqual(public.get(draft.image.url).status_code, 404)
            self.assertEqual(self.client.get(draft.image.url).status_code, 200)
            self.assertEqual(self.client.post(reverse("edit", args=[draft.pk]), {
                **form, "state": "active",
            }).status_code, 302)
            self.assertEqual(public.get(draft.image.url).status_code, 200)
            self.assertEqual(public.get(draft.extra_image.url).status_code, 200)
            search = public.get(reverse("marketplace"), {"q": "South Delhi"})
            self.assertContains(search, "Private book")
            self.assertEqual(list(search.context["items"]), [draft])

            report_url = reverse("report", args=["listing", self.target.pk])
            self.assertRedirects(self.client.post(report_url, {
                "description": "Incorrect item description", "evidence": upload("evidence.png"),
            }), reverse("dashboard"))
            evidence = Dispute.objects.get().evidence
            self.assertEqual(public.get(evidence.url).status_code, 302)
            response = self.client.get(evidence.url)
            self.assertEqual(response.status_code, 200)
            self.assertIn("attachment", response.headers["Content-Disposition"])
            self.assertEqual(b"".join(response.streaming_content), photo_bytes)
            self.client.force_login(self.c)
            self.assertEqual(self.client.get(evidence.url).status_code, 403)

            moderator = User.objects.create_user(username="moderator@example.test", is_staff=True)
            moderator.user_permissions.add(*Permission.objects.filter(
                content_type__app_label="market", codename__in=["view_dispute", "change_dispute"],
            ))
            self.client.force_login(moderator)
            response = self.client.get(evidence.url)
            self.assertEqual(response.status_code, 200)
            response.close()
            issue = Dispute.objects.get()
            self.assertEqual(self.client.post(reverse("admin:market_dispute_change", args=[issue.pk]), {
                "status": "resolved", "_save": "Save",
            }).status_code, 302)
            issue.refresh_from_db()
            self.assertEqual(issue.status, "resolved")
            self.assertTrue(Notice.objects.filter(user=self.a, text__contains="resolved").exists())

    def test_decline_withdraw_and_delivery(self):
        first = self.propose()
        self.act(first, "withdraw")
        first.refresh_from_db()
        self.assertEqual(first.status, "withdrawn")

        self.client.post(reverse("offer", args=[self.target.pk]), {
            **self.payload(), "method": "Delivery", "meeting_location": "Old meeting location",
            "handover": "Arrange a delivery window",
        })
        second = Exchange.objects.latest("pk")
        self.client.force_login(self.b)
        response = self.client.get(reverse("exchange", args=[second.pk]))
        self.assertContains(response, "Arrange a delivery window")
        self.assertNotContains(response, "google.com/maps")
        self.act(second, "decline")
        second.refresh_from_db()
        self.assertEqual(second.status, "declined")
        self.assertEqual(Listing.objects.filter(state="active").count(), 4)
