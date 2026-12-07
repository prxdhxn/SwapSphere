from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Dispute, Listing, Message, Profile, Proposal, Review, Saved


class SignUp(UserCreationForm):
    email = forms.EmailField(max_length=150)
    first_name = forms.CharField(label="Display name", max_length=80)

    class Meta:
        model = User
        fields = ("first_name", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("This email already has an account.")
        return email

    def save(self, commit=True):
        self.instance.username = self.cleaned_data["email"]
        return super().save(commit)


class EmailLogin(AuthenticationForm):
    username = forms.EmailField(label="Email")

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["photo", "bio", "location", "preferences"]
        help_texts = {"location": "Public. Enter a city or neighborhood."}


class ListingForm(forms.ModelForm):
    state = forms.ChoiceField(choices=[("active", "Publish"), ("draft", "Save draft"), ("archived", "Archive")])

    class Meta:
        model = Listing
        fields = ["title", "category", "description", "brand", "condition", "value", "acquired", "includes", "warranty", "location", "wanted", "image", "extra_image", "state"]
        help_texts = {"location": "Public. Enter a city or neighborhood."}
        labels = {"value": "Estimated value (₹)", "wanted": "What would you swap for?", "acquired": "When was it bought?", "includes": "What does it come with?", "warranty": "Warranty status", "image": "Cover photo", "extra_image": "Additional photo"}


class ProposalForm(forms.ModelForm):
    class Meta:
        model = Proposal
        fields = ["items", "cash", "payer", "terms", "method", "meeting_location", "handover"]
        help_texts = {
            "meeting_location": "For in-person swaps, enter a public place and city for the map link.",
            "handover": "Shared with the other participant. Include the time or delivery instructions.",
        }
        labels = {"items": "Items from the requester's listings", "cash": "Cash difference (₹)", "payer": "Who adds the cash?", "handover": "Meeting or delivery arrangements", "terms": "Offer message and terms"}
        widgets = {"items": forms.CheckboxSelectMultiple, "terms": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, requester, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["items"].queryset = Listing.objects.filter(owner=requester, state="active")
        self.fields["items"].error_messages["required"] = "Select at least one active listing to offer."
        self.fields["cash"].required = False

    def clean_cash(self):
        return self.cleaned_data.get("cash") or 0


class NoteForm(forms.ModelForm):
    class Meta:
        model = Saved
        fields = ["note"]


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ["body"]
        labels = {"body": "Message"}


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["overall", "communication", "accuracy", "comment"]
        labels = {"overall": "Overall (1–5)", "accuracy": "Item accuracy (1–5)", "communication": "Communication (1–5)"}


class ReportForm(forms.ModelForm):
    class Meta:
        model = Dispute
        fields = ["description", "evidence"]
