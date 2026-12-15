-- BreedWise AI platform extension schema (SQLite-compatible).
-- Existing users and identifications tables are preserved.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS farmer_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  phone TEXT, village TEXT, district TEXT, state TEXT, farm_name TEXT,
  farm_size_acres REAL, farm_details TEXT, avatar_path TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS animals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  animal_code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL, category TEXT NOT NULL, breed TEXT,
  birth_date TEXT, age_months INTEGER, gender TEXT,
  photo_path TEXT, notes TEXT, status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_animals_owner ON animals(owner_id, status);

CREATE TABLE IF NOT EXISTS animal_documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL, document_type TEXT, file_path TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vaccinations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  vaccine_name TEXT NOT NULL, administered_on TEXT, next_due_on TEXT,
  veterinarian TEXT, notes TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vaccinations_due ON vaccinations(owner_id, next_due_on);
CREATE TABLE IF NOT EXISTS medical_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  visit_date TEXT NOT NULL, veterinarian TEXT, diagnosis TEXT,
  treatment TEXT, prescription_path TEXT, follow_up_on TEXT, notes TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS milk_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  record_date TEXT NOT NULL, session TEXT NOT NULL,
  quantity_litres REAL NOT NULL CHECK(quantity_litres >= 0),
  fat_percent REAL, snf_percent REAL, sale_rate REAL, notes TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(animal_id, record_date, session)
);
CREATE INDEX IF NOT EXISTS idx_milk_owner_date ON milk_records(owner_id, record_date);
CREATE TABLE IF NOT EXISTS feeding_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  record_date TEXT NOT NULL, feed_name TEXT NOT NULL,
  quantity_kg REAL NOT NULL CHECK(quantity_kg >= 0),
  cost REAL NOT NULL DEFAULT 0 CHECK(cost >= 0), notes TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS breeding_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL, event_date TEXT NOT NULL,
  sire_or_bull TEXT, insemination_type TEXT, pregnancy_check_date TEXT,
  result TEXT, expected_calving_date TEXT, notes TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS calving_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  calving_date TEXT NOT NULL, calf_code TEXT, calf_gender TEXT,
  complications TEXT, notes TEXT, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS veterinarians (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  qualification TEXT NOT NULL, specialization TEXT, registration_number TEXT,
  village TEXT, district TEXT, phone TEXT, bio TEXT,
  verification_status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_vets_location ON veterinarians(district, village, verification_status);
CREATE TABLE IF NOT EXISTS vet_appointments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  farmer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  vet_id INTEGER NOT NULL REFERENCES veterinarians(id) ON DELETE CASCADE,
  animal_id INTEGER REFERENCES animals(id) ON DELETE SET NULL,
  appointment_at TEXT NOT NULL, mode TEXT NOT NULL DEFAULT 'in_person',
  reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
  vet_note TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vet_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  appointment_id INTEGER NOT NULL REFERENCES vet_appointments(id) ON DELETE CASCADE,
  uploaded_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  report_path TEXT NOT NULL, description TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS vet_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  appointment_id INTEGER NOT NULL UNIQUE REFERENCES vet_appointments(id) ON DELETE CASCADE,
  farmer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  vet_id INTEGER NOT NULL REFERENCES veterinarians(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
  review TEXT, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS community_posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, visibility TEXT NOT NULL DEFAULT 'public',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_media (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  media_path TEXT NOT NULL, media_type TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id INTEGER REFERENCES post_comments(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS post_likes (
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, PRIMARY KEY(post_id, user_id)
);
CREATE TABLE IF NOT EXISTS farmer_follows (
  follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  followed_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, PRIMARY KEY(follower_id, followed_id),
  CHECK(follower_id <> followed_id)
);
CREATE TABLE IF NOT EXISTS saved_posts (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, PRIMARY KEY(user_id, post_id)
);
CREATE TABLE IF NOT EXISTS community_groups (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL, description TEXT, district TEXT, interest_tag TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS group_members (
  group_id INTEGER NOT NULL REFERENCES community_groups(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  joined_at TEXT NOT NULL, PRIMARY KEY(group_id, user_id)
);
CREATE TABLE IF NOT EXISTS discussions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  group_id INTEGER REFERENCES community_groups(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS content_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  target_type TEXT NOT NULL, target_id INTEGER NOT NULL,
  reason TEXT NOT NULL, details TEXT, status TEXT NOT NULL DEFAULT 'open',
  reviewed_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL, reviewed_at TEXT
);

CREATE TABLE IF NOT EXISTS marketplace_listings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  seller_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  listing_type TEXT NOT NULL, title TEXT NOT NULL, description TEXT,
  category TEXT, breed TEXT, age_months INTEGER, gender TEXT,
  price REAL NOT NULL CHECK(price >= 0), village TEXT, district TEXT,
  photo_path TEXT, status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_marketplace_search ON marketplace_listings(listing_type, category, district, status);
CREATE TABLE IF NOT EXISTS listing_wishlist (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  listing_id INTEGER NOT NULL REFERENCES marketplace_listings(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL, PRIMARY KEY(user_id, listing_id)
);
CREATE TABLE IF NOT EXISTS marketplace_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  listing_id INTEGER NOT NULL REFERENCES marketplace_listings(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, read_at TEXT, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dairy_sales (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sale_date TEXT NOT NULL, quantity_litres REAL NOT NULL CHECK(quantity_litres >= 0),
  rate_per_litre REAL NOT NULL CHECK(rate_per_litre >= 0),
  buyer_name TEXT, payment_status TEXT NOT NULL DEFAULT 'pending',
  paid_at TEXT, notes TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS farm_expenses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expense_date TEXT NOT NULL, category TEXT NOT NULL,
  description TEXT, amount REAL NOT NULL CHECK(amount >= 0),
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS feed_purchases (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purchase_date TEXT NOT NULL, feed_name TEXT NOT NULL,
  quantity_kg REAL NOT NULL CHECK(quantity_kg >= 0),
  total_cost REAL NOT NULL CHECK(total_cost >= 0),
  supplier TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS farm_employees (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL, role TEXT, phone TEXT, salary REAL DEFAULT 0,
  joined_on TEXT, active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  animal_id INTEGER REFERENCES animals(id) ON DELETE CASCADE,
  reminder_type TEXT NOT NULL, title TEXT NOT NULL, due_at TEXT NOT NULL,
  details TEXT, status TEXT NOT NULL DEFAULT 'pending',
  created_at TEXT NOT NULL, completed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON reminders(status, due_at);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  notification_type TEXT NOT NULL, message TEXT NOT NULL,
  target_url TEXT, read_at TEXT, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id, read_at, created_at);

CREATE TABLE IF NOT EXISTS government_resources (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  resource_type TEXT NOT NULL, title TEXT NOT NULL, summary TEXT,
  eligibility TEXT, application_process TEXT, official_url TEXT,
  published INTEGER NOT NULL DEFAULT 0, verified_on TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS community_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT, venue TEXT,
  district TEXT, starts_at TEXT NOT NULL, ends_at TEXT,
  contact_info TEXT, published INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
