# SwapSphere
A Django community marketplace for swapping pre-owned items. Python 3.12 is recommended. SQLite stores the data locally. Original product illustrations are included for the demo listings.

## Start on Windows
1. Extract the entire ZIP. In VS Code, open the **SwapSphere** folder containing manage.py.
2. Run **start_windows.bat**. It creates a virtual environment, installs requirements, runs migrations, loads demo data on first launch, runs the included tests, and starts the server. First-time installation requires internet access.
3. Open **http://127.0.0.1:8000/**. Stop the server with Ctrl+C. Your database and uploads survive a restart.

For F5 debugging, install the VS Code Python and Python Debugger extensions, select the interpreter in .venv, stop any server already using port 8000, and choose **SwapSphere · Django**. Set a breakpoint in market/views.py and open a listing.

## Manual setup on macOS or Linux
Run the following in the extracted project folder.
```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```
On Windows, use the launcher or run the Django commands with .venv\Scripts\python.exe.

## Demo a complete swap
Use two browsers or a private window so both members stay signed in. Demo logins are **mira@example.test** and **arjun@example.test**, both with password **SwapDemo!253**. These are local classroom fixtures. To start with an empty marketplace, use manual setup and omit seed_demo.

1. As Mira, open Arjun’s acoustic guitar. Offer the compact camera, enter the cash difference if any, and propose handover terms.
2. As Arjun, open **My swaps**, select the incoming offer, and send a counter-offer with revised terms. Send a message in the conversation.
3. As Mira, accept the latest offer. The guitar and camera become reserved together. Conflicting pending swaps close automatically.
4. Confirm handover from both accounts. Both listings become exchanged and each participant can leave one review.
5. For moderation, file a report from a listing, profile or swap. Run `python manage.py createsuperuser` and visit **/admin/**. Change a report’s status and check the reporting member’s dashboard. To delegate moderation, mark the user as staff in Admin and add them to the seeded Moderators group.

## INT253 practical map
| Unit | Code and demonstration |
| --- | --- |
| I — Project and apps | manage.py, config/ and market/. Run python manage.py check, showmigrations and help. |
| II — Views and URLs | market/urls.py uses integer parameters and a regex category route. Open an unknown URL for 404. Private offer pages check membership. |
| III — Templates and tests | templates/base.html provides inheritance. home.html loops over listings and includes card.html. Use the VS Code debug configuration and run python manage.py test. Production-style error templates can be checked with DEBUG disabled. |
| IV — Forms | GET searches listings. POST creates listings, offers, messages and reviews. market/forms.py validates input, templates include CSRF tokens, and successful writes redirect. |
| V — Models, migrations and Admin | market/models.py includes foreign keys, one-to-one profiles and multi-item proposals. Migrations configure the schema and initial categories. Admin manages records, permissions and groups. |
| VI — Cookies, sessions and authentication | Sort listings by value, then reopen the marketplace to see the cookie preference. Open listings and look at Recently viewed under My swaps. Login and POST logout use Django sessions. |

## Shell practical
Run `python manage.py shell` and enter the following to insert, update and delete a practice category.
```python
from market.models import Category
category = Category.objects.create(name="Practice", slug="practice")
category.name = "Workshop practice"
category.save(update_fields=["name"])
Category.objects.filter(slug="practice").values("name", "slug")
category.delete()
```
After intentional schema changes, use `python manage.py makemigrations market`, inspect the migration, then run `python manage.py migrate`. To run the included regression suite, use `python manage.py test market`. Use `python manage.py makemigrations --check --dry-run` to check migration drift.

## Scope
Cash differences are recorded as terms between members. Signed-in members get an in-app alert for new activity. My Swaps shows the notification history, and the exchange page shows messages on refresh. The exchange records store handover details privately for participants. DEBUG defaults to local development. Public hosting requires a Python/Django-capable server, its own secret key, allowed hosts and configured static/media serving. Evidence downloads must use the permission-checked Django route. Demo credentials are for local use.

## Deploy on Render

1. Put this project in a dedicated Git repository with `manage.py` and `render.yaml` at the root. The ignore file excludes local secrets, the SQLite database, and uploads.
2. Create a Render Blueprint from that repository. The blueprint uses a paid Starter web service with a 1 GB persistent upload disk. Supply `DATABASE_URL` from a PostgreSQL database with permission to run migrations. A Render Postgres internal URL works. For Supabase, use its session pooler (port 5432) when the direct connection is unavailable. Plan and disk charges apply.
3. Render installs dependencies and collects static files, applies migrations before starting Gunicorn, and checks `/healthz/` before routing traffic. The `.onrender.com` hostname is allowed automatically. Set `DJANGO_ALLOWED_HOSTS` if you add a custom domain.
4. Use the Render Shell to run `python manage.py createsuperuser` for moderation. For delegated moderation, create a staff group with permissions to view and change disputes in Django Admin.
5. On the live HTTPS URL, create two test accounts and repeat the full swap above using new listings. Confirm that uploaded images remain available after a redeploy. Existing local data and uploads require a separate transfer if you choose to keep them.

Listing and profile locations are entered manually. An in-person proposal can include a separate public meeting place for the directions link. Delivery instructions and report attachments are accessible through the app's permission-checked pages. Account recovery by email requires a separate email setup and feature.

For a local test run isolated from any database configured in your `.env`, set `DATABASE_URL=sqlite:///:memory:` in your shell and run `python manage.py test`.


## Project planning: GitHub issues and milestones

The SwapSphere development work is tracked through the following GitHub issues:

- #1 — Implement User Registration
- #2 — Display Item Listings
- #3 — Add Swap Request Feature
- #4 — Implement Swap Approval Workflow
- #5 — Fix Invalid Login Error
- #6 — Test Swap Flow End to End

Planned delivery milestones:

- Requirement Analysis and UI Design
- Application Development
- Testing and Deployment

The issues provide requirement statements and acceptance criteria for planning, implementation, and validation.
