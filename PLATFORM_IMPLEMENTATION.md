# BreedWise AI platform expansion

This branch extends the existing Flask application with a first integrated livestock-platform implementation while preserving the existing login, AI identification, history, breed catalogue, weather and nearby-record pages. The feature branch is still under development and has not been merged or deployed.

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
| `/animals/<id>/documents` | POST | Upload an owner-only animal document (PDF/image) |
| `/animals/<id>/qr` | GET | Generate an animal QR code PNG |
| `/animals/<id>/records/<type>` | POST | Add medical, feeding, breeding or calving records |
| `/community/posts` | GET, POST | Read/create community posts |
| `/community/posts/<id>/like` | POST | Toggle like |
| `/community/posts/<id>/comments` | POST | Add comment |
| `/community/posts/<id>/media` | POST | Upload post image/video (post owner only) |
| `/profile` | GET, POST | Read/update farmer profile |
| `/farmers/<id>/follow` | POST | Toggle farmer follow |
| `/groups` | GET, POST | Browse/create farmer groups |
| `/groups/<id>/join` | POST | Join a farmer group |
| `/saved-posts` | GET, POST | List/save posts |
| `/saved-posts/<id>` | DELETE | Unsave a post |
| `/marketplace/listings` | GET, POST | Browse/create listings |
| `/marketplace/listings/<id>/wishlist` | POST | Toggle listing wishlist |
| `/marketplace/listings/<id>/messages` | GET, POST | Buyer/seller messages |
| `/vets` | GET | Find verified veterinarians |
| `/vets/profile` | POST | Create/update vet profile (pending verification) |
| `/appointments` | GET, POST | List/book appointments |
| `/appointments/<id>/cancel` | POST | Cancel own appointment |
| `/appointments/<id>/reviews` | POST | Review a completed appointment |
| `/vet/appointments` | GET | Veterinarian appointment dashboard |
| `/vet/appointments/<id>/status` | POST | Vet accepts/rejects/reschedules/completes appointment |
| `/vet/appointments/<id>/reports` | POST | Upload a PDF vet report |
| `/dairy/summary` | GET | Milk, sales and expense totals |
| `/dairy/sales` | POST | Record milk sales |
| `/dairy/expenses` | POST | Record farm expenses |
| `/dairy/feed-purchases` | POST | Record feed purchases |
| `/dairy/employees` | GET, POST | Manage farm employees |
| `/dairy/report?month=YYYY-MM` | GET | Monthly income/expense summary |
| `/exports/animals.xlsx` | GET | Download animal register as Excel |
| `/exports/dairy.pdf` | GET | Download dairy report as PDF |
| `/reminders` | GET, POST | List/create reminders |
| `/reminders/process-due` | POST | Create in-app notifications for due reminders when workspace is opened |
| `/notifications` | GET | List in-app notifications |
| `/notifications/<id>/read` | POST | Mark notification read |
| `/resources` | GET | Published government resources |
| `/events` | GET | Published community events |
| `/admin/overview` | GET | Admin record counts |
| `/admin/vets/<id>/verify` | POST | Verify veterinarian |
| `/admin/vets/pending` | GET | List pending vet applications |
| `/admin/resources` | POST | Publish/update government resource records |
| `/admin/events` | POST | Publish farmer events |
| `/admin/reports` | GET | List open moderation reports |
| `/admin/reports/<id>/resolve` | POST | Resolve a moderation report |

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

## Current limitations and remaining production work

- Animal document and community media uploads validate extensions and basic file signatures, use random filenames and store within the configured upload directory. The current application request limit is 8 MB; video upload is therefore limited and not suitable for large clips. Persistent storage depends on the host.
- QR codes are generated on demand. They contain a readable animal ID and summary; they are not a public URL or a substitute for login-protected records.
- Vet workflow includes profile verification, appointments, status changes, PDF reports and reviews. Live video calling is not included; it needs a separately selected provider and should not be advertised as available yet.
- Marketplace messaging is text-based only; no real-time chat/push delivery is included.
- Due reminders are converted into in-app notifications when a signed-in farmer opens the workspace and the processor runs. There is no always-running scheduler or SMS/email delivery configured.
- PDF export currently covers dairy records and Excel export covers animal registers. Additional export templates are still needed.
- The admin centre currently supports pending-vet review, report resolution, and publishing resources/events. Broader account/listing/post moderation and audit logs remain to be built.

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
