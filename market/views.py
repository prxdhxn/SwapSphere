from PIL import Image, UnidentifiedImageError

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, connection, transaction
from django.db.models import Avg, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import ListingForm, MessageForm, NoteForm, ProfileForm, ProposalForm, ReportForm, ReviewForm, SignUp
from .models import Category, Dispute, Exchange, Listing, Notice, Profile, Proposal, Review, Saved


@require_GET
def health(request):
    Category.objects.exists()
    return HttpResponse("ok", content_type="text/plain")


def lock_trade_writes(request):
    # Pending offers can overlap through any listing, including counter-offers.
    # Keep the dependent writes in one order across PostgreSQL workers.
    # SQLite starts these transactions with BEGIN IMMEDIATE.
    if request.method == "POST" and connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [253, 1])


def form_page(request, title, form, button="Save"):
    return render(request, "form.html", {"title": title, "form": form, "button": button})


def visible(request):
    query = Q(state__in=["active", "reserved", "exchanged"])
    if request.user.is_authenticated:
        query |= Q(owner=request.user)
    return Listing.objects.select_related("owner", "category").filter(query)


def open_offers(user):
    return Exchange.objects.filter(requester=user, status__in=("pending", "accepted")).order_by("-pk")


def with_open_offer(items, user):
    if user.is_authenticated:
        offer_id = open_offers(user).filter(target_id=OuterRef("pk")).values("pk")[:1]
        return items.annotate(open_offer_id=Subquery(offer_id))
    return items


@require_GET
def marketplace(request, slug=None):
    category = get_object_or_404(Category, slug=slug) if slug else None
    items = visible(request).filter(state="active")
    q = request.GET.get("q", "").strip()
    if category:
        items = items.filter(category=category)
    if q:
        items = items.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(location__icontains=q) | Q(wanted__icontains=q))
    order = request.GET.get("sort", request.COOKIES.get("market_order", "new"))
    if order not in ("new", "value"):
        order = "new"
    ordered_items = items.order_by("value", "pk") if order == "value" else items.order_by("-created")
    response = render(request, "marketplace.html", {
        "items": with_open_offer(ordered_items, request.user),
        "categories": Category.objects.all().order_by("name"),
        "category": category,
        "q": q,
        "order": order,
        "total_count": items.count(),
    })
    if "sort" in request.GET:
        response.set_cookie("market_order", order, max_age=2592000, samesite="Lax")
    return response


@require_GET
def home(request, slug=None):
    if slug or request.GET.get("q") or request.GET.get("sort"):
        return marketplace(request, slug=slug)
    items = visible(request).filter(state="active").order_by("-created")
    items = with_open_offer(items, request.user)
    categories = Category.objects.all().order_by("name")
    return render(request, "home.html", {
        "items": items,
        "featured_items": items[:4],
        "categories": categories,
        "total_active": items.count(),
    })


@require_http_methods(["GET", "POST"])
def signup(request):
    form = SignUp(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
                Profile.objects.create(user=user)
        except IntegrityError:
            form.add_error("email", "This email is already registered.")
        else:
            login(request, user)
            return redirect("profile_edit")
    return form_page(request, "Join SwapSphere", form, "Create account")


@require_GET
def member(request, pk):
    person = get_object_or_404(User, pk=pk, is_active=True)
    viewer = request.user
    profile_offers = []
    if viewer.is_authenticated:
        if viewer == person:
            participants = Q(requester=viewer) | Q(target__owner=viewer)
        else:
            participants = Q(requester=viewer, target__owner=person) | Q(requester=person, target__owner=viewer)
        profile_offers = Exchange.objects.filter(participants, status__in=("pending", "accepted")).select_related(
            "target",
        ).order_by("-pk")[:6]
    return render(request, "member.html", {
        "person": person,
        "profile": Profile.objects.filter(user=person).first(),
        "items": with_open_offer(visible(request).filter(owner=person, state="active"), viewer),
        "rating": person.feedback.aggregate(score=Avg("overall"))["score"],
        "profile_offers": profile_offers,
    })


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    form = ProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("member", request.user.pk)
    return form_page(request, "Edit your profile", form)


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def listing_edit(request, pk=None):
    lock_trade_writes(request)
    item = get_object_or_404(Listing, pk=pk, owner=request.user) if pk else Listing(owner=request.user)
    if item.state in ("reserved", "exchanged"):
        raise PermissionDenied
    form = ListingForm(request.POST or None, request.FILES or None, instance=item)
    if request.method == "POST" and form.is_valid():
        item = form.save()
        return redirect("listing", item.pk)
    return form_page(request, "Edit listing" if pk else "List an item", form, "Save listing")


@require_GET
def listing(request, pk):
    item = get_object_or_404(with_open_offer(visible(request), request.user), pk=pk)
    recent = request.session.get("recent", [])
    request.session["recent"] = [pk] + [v for v in recent if v != pk][:5]
    saved = Saved.objects.filter(user=request.user, listing=item).first() if request.user.is_authenticated else None
    return render(request, "listing.html", {"item": item, "saved": saved, "note_form": NoteForm(instance=saved)})


@login_required
@require_POST
def save_item(request, pk):
    item = get_object_or_404(visible(request), pk=pk)
    if request.POST.get("remove"):
        Saved.objects.filter(user=request.user, listing=item).delete()
    else:
        form = NoteForm(request.POST)
        if not form.is_valid():
            return form_page(request, "Save to wishlist", form)
        Saved.objects.update_or_create(user=request.user, listing=item, defaults=form.cleaned_data)
    return redirect("listing", pk)


@login_required
@require_GET
def dashboard(request):
    user = request.user
    notices = list(Notice.objects.filter(user=user).order_by("-pk")[:30])
    if notices and notices[0].pk > request.session.get("notice_seen_through", 0):
        request.session["notice_seen_through"] = notices[0].pk
    return render(request, "dashboard.html", {"items": Listing.objects.filter(owner=user).order_by("-pk"),
        "exchanges": Exchange.objects.filter(Q(requester=user) | Q(target__owner=user)).select_related("target").order_by("-pk"),
        "saved": Saved.objects.filter(user=user, listing__in=visible(request)).select_related("listing"),
        "recent": visible(request).filter(pk__in=request.session.get("recent", [])),
        "notices": notices, "reports": Dispute.objects.filter(author=user)})


@never_cache
@login_required
@require_GET
def notification_summary(request):
    latest = Notice.objects.filter(
        user=request.user, pk__gt=request.session.get("notice_seen_through", 0),
    ).order_by("-pk").values_list("text", flat=True).first()
    return JsonResponse({"latest": latest})


def participant(request, pk):
    return get_object_or_404(Exchange.objects.select_related("target__owner", "requester").filter(
        Q(requester=request.user) | Q(target__owner=request.user)), pk=pk)


def notify(exchange, user, text):
    Notice.objects.create(exchange=exchange, user=user, text=text)


def write_proposal(form, exchange, user):
    proposal = form.save(commit=False)
    proposal.exchange = exchange
    proposal.author = user
    proposal.save()
    form.save_m2m()


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def offer(request, pk):
    lock_trade_writes(request)
    target = get_object_or_404(with_open_offer(visible(request), request.user), pk=pk)
    if target.open_offer_id:
        return redirect("exchange", target.open_offer_id)
    if target.state != "active":
        raise Http404
    if target.owner_id == request.user.pk:
        raise PermissionDenied

    title = f"Offer a swap for {target.title}"
    form = ProposalForm(request.POST if request.method == "POST" else None, requester=request.user)
    if not form.fields["items"].queryset.exists():
        return render(request, "form.html", {"title": title, "offer_listing_required": True})
    if form.is_bound:
        if form.is_valid():
            exchange = Exchange.objects.create(target=target, requester=request.user)
            write_proposal(form, exchange, request.user)
            sender = request.user.get_short_name()[:80] or "A member"
            notify(exchange, target.owner, f"{sender} sent you a trade offer for {target.title}.")
            messages.success(request, "Trade offer sent. The listing owner will see it in My Swaps.")
            return redirect("exchange", exchange.pk)
        messages.error(request, "Your offer was not sent. Check the highlighted fields and try again.")
    return form_page(request, title, form, "Send offer")


@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def exchange(request, pk):
    lock_trade_writes(request)
    swap = participant(request, pk)
    latest = swap.proposals.order_by("-pk").first()
    if not latest:
        raise Http404
    can_reply = swap.status == "pending" and request.user != latest.author
    reviewed = swap.reviews.filter(author=request.user).exists()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "message":
            form = MessageForm(request.POST)
            if not form.is_valid():
                context = context_for_exchange(swap, latest, can_reply, reviewed)
                context["message_form"] = form
                return render(request, "exchange.html", context)
            message = form.save(commit=False)
            message.exchange, message.author = swap, request.user
            message.save()
            notify(swap, swap.other(request.user), f"New message about {swap.target.title}")
        elif action == "review" and swap.status == "completed" and not reviewed:
            form = ReviewForm(request.POST)
            if not form.is_valid():
                context = context_for_exchange(swap, latest, can_reply, reviewed)
                context["review_form"] = form
                return render(request, "exchange.html", context)
            else:
                review = form.save(commit=False)
                review.author, review.recipient, review.exchange = request.user, swap.other(request.user), swap
                review.save()
                notify(swap, review.recipient, "You received new feedback.")
        elif action == "confirm" and swap.status == "accepted":
            field = "requester_confirmed" if request.user == swap.requester else "owner_confirmed"
            if not getattr(swap, field):
                setattr(swap, field, True)
                if swap.owner_confirmed and swap.requester_confirmed:
                    swap.status = "completed"
                    Listing.objects.filter(Q(pk=swap.target_id) | Q(pk__in=latest.items.values("pk"))).update(state="exchanged")
                swap.save()
                notify(swap, swap.other(request.user), "Handover confirmation recorded.")
        elif action in ("accept", "decline", "withdraw", "counter"):
            if swap.status != "pending" or str(latest.pk) != request.POST.get("version"):
                messages.error(request, "The offer changed. Check the latest terms before responding.")
                return redirect("exchange", pk)
            if (action == "withdraw" and request.user != latest.author) or (action != "withdraw" and not can_reply):
                raise PermissionDenied
            if action == "counter":
                form = ProposalForm(request.POST, requester=swap.requester)
                if not form.is_valid():
                    return render(request, "exchange.html", context_for_exchange(swap, latest, can_reply, reviewed, form))
                write_proposal(form, swap, request.user)
                sender = request.user.get_short_name()[:80] or "A member"
                notify(swap, swap.other(request.user), f"{sender} sent you a counter-offer for {swap.target.title}.")
                return redirect("exchange", pk)
            if action == "accept":
                ids = {swap.target_id, *latest.items.values_list("pk", flat=True)}
                if Listing.objects.filter(pk__in=ids, state="active").count() != len(ids):
                    messages.error(request, "An item is unavailable. Revise or decline this offer.")
                    return redirect("exchange", pk)
                Listing.objects.filter(pk__in=ids).update(state="reserved")
                # Only the current version of another offer can conflict.
                for other in Exchange.objects.filter(status="pending").exclude(pk=pk):
                    current = other.proposals.order_by("-pk").first()
                    if other.target_id in ids or (current and current.items.filter(pk__in=ids).exists()):
                        other.status = "unavailable"
                        other.save(update_fields=["status"])
                        for user in (other.requester, other.target.owner):
                            notify(other, user, "An item in this offer was reserved in another exchange.")
            swap.status = {"accept": "accepted", "decline": "declined", "withdraw": "withdrawn"}[action]
            swap.save(update_fields=["status"])
            notify(swap, swap.other(request.user), f"Offer {swap.status} for {swap.target.title}")
        else:
            raise PermissionDenied
        return redirect("exchange", pk)
    return render(request, "exchange.html", context_for_exchange(swap, latest, can_reply, reviewed))


def context_for_exchange(swap, latest, can_reply, reviewed, counter=None):
    return {"swap": swap, "latest": latest, "can_reply": can_reply, "reviewed": reviewed,
        "counter": counter if counter is not None else ProposalForm(instance=latest, requester=swap.requester),
        "message_form": MessageForm(), "review_form": ReviewForm()}


@login_required
@require_http_methods(["GET", "POST"])
def report(request, kind, pk):
    if kind == "exchange":
        subject = participant(request, pk)
    elif kind == "listing":
        subject = get_object_or_404(visible(request), pk=pk)
    else:
        subject = get_object_or_404(User, pk=pk, is_active=True)
    form = ReportForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        issue = form.save(commit=False)
        issue.author = request.user
        setattr(issue, kind, subject)
        issue.save()
        messages.success(request, "Report submitted. Track its progress on your dashboard.")
        return redirect("dashboard")
    return form_page(request, "Report a concern", form, "Submit report")


@login_required
@require_GET
def evidence(request, name):
    issue = get_object_or_404(Dispute, evidence="evidence/" + name)
    if request.user != issue.author and not request.user.has_perm("market.view_dispute"):
        raise PermissionDenied
    try:
        return FileResponse(issue.evidence.open("rb"), as_attachment=True, content_type="application/octet-stream")
    except FileNotFoundError as exc:
        raise Http404 from exc


@require_GET
def item_photo(request, name):
    path = f"items/{name}"
    item = visible(request).filter(Q(image=path) | Q(extra_image=path)).first()
    if item is None:
        raise Http404
    return photo_response(item.image if item.image.name == path else item.extra_image)


@require_GET
def profile_photo(request, name):
    profile = get_object_or_404(Profile, user__is_active=True, photo=f"profiles/{name}")
    return photo_response(profile.photo)


def photo_response(photo):
    try:
        file = photo.storage.open(photo.name, "rb")
    except FileNotFoundError as exc:
        raise Http404 from exc
    try:
        with Image.open(file) as image:
            content_type = Image.MIME.get(image.format, "application/octet-stream")
        file.seek(0)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        file.close()
        raise Http404 from exc
    if not content_type.startswith("image/"):
        file.close()
        raise Http404
    response = FileResponse(file, content_type=content_type)
    response["Cache-Control"] = "private, no-cache"
    return response
