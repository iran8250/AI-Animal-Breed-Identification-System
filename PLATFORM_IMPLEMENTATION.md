# BreedWise AI platform expansion

This branch adds the first backend foundation for the livestock-management platform while preserving the existing Flask login, identification, history, breed catalogue, weather and nearby-record pages.

## Architecture in this branch

- Existing Flask application remains the single web application.
- Existing signed Flask session authentication is reused.
- SQLite remains the current database engine for compatibility with the existing code.
- `platform_schema.sql` adds tables for farmer profiles, animals, medical/vaccination records, milk/feed/breeding/calving, vets and appointments, community, marketplace, dairy finances, reminders, notifications, resources and events.
- `platform_api.py` provides authenticated JSON endpoints.
- `platform_db.py` runs additive schema setup and adds the `users.role` column without replacing existing users.
- Database and upload paths can be configured for a mounted persistent directory.

## API endpoints added

All endpoints below are under `/api/platform`.

| Endpoint | Method | Purpose |
|---|---|---|
| `/health` | GET | API health |
| `/csrf` | GET | Obtain a CSRF token while signed in |
| `/animals` | GET, POST | List/create the current farmer's animals |
| `/animals/<id>` | GET | Animal profile and health/production records |
| `/animals/<id>/vaccinations` | POST | Add vaccination |
| `/animals/<id>/milk` | POST | Add morning/evening milk record |
| `/community/posts` | GET, POST | Read/create community posts |
| `/community/posts/<id>/like` | POST | Toggle like |
| `/community/posts/<id>/comments` | POST | Add comment |
| `/marketplace/listings` | GET, POST | Browse/create listings |
| `/vets` | GET | Find verified veterinarians |
| `/vets/profile` | POST | Create/update vet profile (pending verification) |
| `/appointments` | POST | Book appointment with verified vet |
| `/dairy/summary` | GET | Milk, sales and expense totals |
| `/reminders` | GET, POST | List/create reminders |
| `/notifications` | GET | List in-app notifications |
| `/notifications/<id>/read` | POST | Mark notification read |
| `/resources` | GET | Published government resources |
| `/events` | GET | Published community events |
| `/admin/overview` | GET | Admin record counts |
| `/admin/vets/<id>/verify` | POST | Verify veterinarian |

## API security

- API routes require the existing authenticated Flask session except `/health`.
- State-changing API requests are protected by Flask-WTF CSRF. Fetch `/api/platform/csrf` first and send the returned value in an `X-CSRFToken` header on POST requests.
- Queries use parameterized SQL and farmer-owned animal records are scoped to the signed-in user.
- Admin access uses `users.role='admin'`. Set `ADMIN_EMAIL` to an existing account's email at startup to assign the initial administrator role.
- This project is not yet a payment platform. Do not collect payment-card details.

## Persistent storage configuration

For a host that provides a persistent mounted volume, configure:

- `DATABASE_PATH=/data/animal_breed.db`
- `UPLOAD_FOLDER=/data/uploads`
- Mount the persistent volume at `/data`.

The existing code defaults to local project paths when these variables are not set. On a host with an ephemeral filesystem, database and uploaded files can be lost after restart/redeploy. A mounted persistent volume may not be included in a provider's free tier.

## Free-tier deployment reality

This branch is designed to keep the existing app as one Flask deployment and to avoid requiring separate paid microservices. It does not make hosting, persistent storage, AI inference, SMS, video calls or unlimited media free. Verify the provider's current plan and resource quotas before deploying. The included YOLO/PyTorch model can exceed a small free instance's memory; test inference on the target host before enabling it for public use.

## Not yet complete in this branch

The schema/API foundation is not the finished product UI. The next implementation work is:
1. Farmer profile, animal and records pages with upload/QR handling.
2. Community UI, follows, groups, saved posts, moderation/report workflows and notifications.
3. Vet availability, appointment lifecycle, reports and reviews.
4. Marketplace wishlist, seller management, messaging and reporting.
5. Dairy sales, feed purchases, employee and expense forms plus monthly reports.
6. Reminder delivery/overdue processing, admin publishing tools and PDF/Excel export.
7. Automated tests, accessibility, security review and deployment smoke tests.

Do not present a module as production-ready until its UI, API, validation, authorization and tests are complete.
