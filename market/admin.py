from django.contrib import admin
from .models import Category, Dispute, Exchange, Listing, Message, Notice, Profile, Proposal, Review, Saved

admin.site.site_header = "SwapSphere administration"


@admin.register(Dispute)
class DisputeAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "status"]
    list_filter = ["status"]
    readonly_fields = ["author", "member", "listing", "exchange", "description", "evidence"]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and "status" in form.changed_data:
            Notice.objects.create(user=obj.author, exchange=obj.exchange, text=f"Report #{obj.pk} is now {obj.status}.")


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "category", "state"]
    list_filter = ["category", "state"]
    search_fields = ["title", "owner__username"]


admin.site.register([Category, Profile, Exchange, Proposal, Message, Saved, Review, Notice])
