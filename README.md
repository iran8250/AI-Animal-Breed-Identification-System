# BreedWise AI — Phases Development Pack

## Implemented source code
Flask + SQLite app, YOLO inference integration, EfficientNet-B0 classifier integration, YOLO and EfficientNet training scripts, weather API, Leaflet map, verified nearby-record API and CSV importer.

## Critical model/data note
This source package does not include trained weights or a verified animal dataset. Actual breed predictions require training. A standard COCO YOLO model does not cover all target livestock categories, especially buffalo and goat; train a custom detector. Crossbreed prediction is not implemented because it requires separate expert-labelled training and validation data.

## Install and run (Windows)
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python app.py
```
Open http://127.0.0.1:5000. If PyTorch install fails, use the correct CPU/CUDA command from https://pytorch.org/get-started/locally/.

## Phase 2: YOLO detector
Prepare YOLO-format bounding-box dataset. Use `dataset.yaml.example` as a template. Detector labels should be cattle, buffalo, goat, sheep, dog, cat, horse. Train: `python train_yolo.py --data dataset.yaml --epochs 80`. Copy `runs/animal_detection/breedwise_detector/weights/best.pt` to `models/yolo_animal.pt`. YOLO detects animal category and location, not breed.

## Phase 3: Breed dataset
Create `dataset/train/Cattle__Gir/`, `dataset/val/Cattle__Gir/`, etc. Use enough expert-verified images per breed, maintain balanced classes, record source/license, and keep animals/farms separated between train and test to reduce leakage. Start with a small number of breeds before expanding.

## Phase 4: EfficientNet training
Run `python train_classifier.py --data dataset --epochs 12 --batch-size 16`. Outputs `models/breed_efficientnet.pth` and `models/class_names.json`. Review printed classification report and confusion matrix. Keep an untouched test set for final evaluation.

## Phase 5: Flask integration
The app reads model paths from `.env`: YOLO_MODEL_PATH, BREED_MODEL_PATH, BREED_CLASSES_PATH. Default paths point to `models/`. Restart Flask after adding weights.

## Phase 6: Weather
Set `OPENWEATHER_API_KEY` in `.env` using an OpenWeatherMap API key. Browser geolocation permission is required.

## Phase 7: Nearby breed records
Fill `data/verified_breed_records_template.csv` only with real, traceable, authorized local survey/open-data records. Import: `python import_breed_records.py data/your_records.csv`. Only rows with `verified=1` appear through the nearby API.

## Phase 8: Testing
Test registration/login/logout, invalid uploads, missing model behavior, trained detector/classifier predictions, category mismatch, weather API success/failure, denied geolocation, verified nearby record radius filtering, and inference on unseen animals/farms. Report class-wise precision, recall, F1, confusion matrix, and inference time.

## Deployment security
Set a strong SECRET_KEY, disable Flask debug mode, add HTTPS, CSRF protection, rate limiting, upload scanning/retention controls, admin authorization, and database backups. Development server is not production-ready.

## Authentication and recent reliability fixes

- Passwords are stored as Werkzeug password hashes, never as plain text.
- Browser login uses Flask's signed session cookie; this project does not issue JWT access or refresh tokens.
- Registration now returns a response on GET and on failed POST requests.
- Login and registration rotate the session contents before setting the authenticated user.
- Login, registration, image upload, and logout forms use Flask-WTF CSRF protection.
- Logout is POST-only.
- Successful and unsuccessful AI analysis outcomes are stored in the signed-in user's identification history.
- Uploaded images are normalized to JPEG before being stored, and the saved filename is unique.
- Production session cookies use HttpOnly, Secure (when production is detected), and SameSite=Lax settings.

### Deployment environment

Install dependencies with `pip install -r requirements.txt`. Configure these variables in the hosting dashboard:

- `SECRET_KEY`: required in production; use a long random secret and keep it private.
- `OPENWEATHER_API_KEY`: optional, needed for OpenWeatherMap features.
- `YOLO_MODEL_PATH`, `BREED_MODEL_PATH`, `BREED_CLASSES_PATH`: paths to the trained model assets.

The included `Procfile` starts Gunicorn. The included `runtime.txt` selects Python 3.12.8.

**Important for hosting:** this repository currently uses SQLite at `animal_breed.db`. On hosts with an ephemeral filesystem, SQLite records and uploaded images can be lost when the instance is replaced or restarted. Configure a persistent disk and store the database/uploads there, or migrate to a managed PostgreSQL database before relying on this app for durable user data. Do not commit real API keys, `.env` files, user databases, uploads, or private model weights.


## Complete livestock platform development

Development is being added incrementally on the `feature/complete-livestock-platform` branch. The existing authentication, AI identification, weather, breed catalogue and history routes are retained.

### Database foundation added
- Additive SQLite migration: `migrations/001_farm_platform.sql`.
- Role records for farmer, veterinarian and admin accounts.
- Schema for farmer profiles, community posts/interactions/groups/discussions/reports/notifications.
- Animal register, vaccinations, medical records, milk, feeding, breeding, calving and documents.
- Veterinarian profiles, verification status, availability, appointments, chat messages, reports and reviews.
- Marketplace listings, wishlists, buyer/seller messages and listing reports.
- Dairy sales, expenses, feed purchases, employees, reminders, educational resources and community events.
- Migration is applied from `database.init_db()` and uses idempotent table/index creation.

### First usable module added
- `/animals`: register and list animals with generated unique animal codes.
- `/animals/<id>`: owner-scoped animal profile.
- Add vaccination, milk (morning/evening), feeding and medical-history records.
- New accounts receive the farmer role; existing accounts are backfilled on successful login.
- Navigation includes **My Animals**.

### Test
Run:
```bash
python -m unittest discover -s tests -v
```

### Deployment and cost note
This branch is a development milestone, not a claim that every listed module is finished. Veterinary workflows, marketplace, dairy finance, automated reminders, resources, events, admin workflows, photo/video/document uploads, QR generation, animal breeding/calving screens, discussion forums and PDF/Excel export still need their application/UI implementation and end-to-end testing. Free hosting quotas cannot guarantee unlimited AI inference, persistent storage or 24/7 uptime. Keep the original `main` branch unchanged until the feature branch has been tested locally and on the chosen host.

The current application database layer is SQLite. A single-provider deployment can keep SQLite only when the provider supplies a persistent volume mounted to the configured database path; otherwise data can be lost on redeploy/restart. A PostgreSQL migration is a separate deployment task and must preserve existing users and identification history.
