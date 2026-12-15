-- BreedWise AI farm platform schema (SQLite, migration 001)
-- Existing users and identification history remain unchanged.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS user_roles (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role TEXT NOT NULL CHECK (role IN ('farmer','veterinarian','admin')),
  assigned_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, role)
);

CREATE TABLE IF NOT EXISTS farmer_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  village TEXT, district TEXT, state TEXT, farm_name TEXT, farm_size_acres REAL,
  contact_phone TEXT, bio TEXT, avatar_path TEXT, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS community_posts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL DEFAULT '', visibility TEXT NOT NULL DEFAULT 'public'
    CHECK (visibility IN ('public','group')),
  group_id INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS post_media (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  media_path TEXT NOT NULL, media_type TEXT NOT NULL CHECK (media_type IN ('image','video')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS post_likes (
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(post_id,user_id)
);
CREATE TABLE IF NOT EXISTS post_comments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id INTEGER REFERENCES post_comments(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS saved_posts (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  post_id INTEGER NOT NULL REFERENCES community_posts(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id,post_id)
);
CREATE TABLE IF NOT EXISTS community_groups (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, description TEXT,
  district TEXT, interest_tag TEXT, created_by INTEGER REFERENCES users(id),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS group_members (
  group_id INTEGER NOT NULL REFERENCES community_groups(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(group_id,user_id)
);
CREATE TABLE IF NOT EXISTS farmer_follows (
  follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  followed_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(follower_id,followed_id), CHECK(follower_id <> followed_id)
);
CREATE TABLE IF NOT EXISTS discussion_topics (
  id INTEGER PRIMARY KEY AUTOINCREMENT, author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  group_id INTEGER REFERENCES community_groups(id) ON DELETE SET NULL,
  title TEXT NOT NULL, body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS discussion_replies (
  id INTEGER PRIMARY KEY AUTOINCREMENT, topic_id INTEGER NOT NULL REFERENCES discussion_topics(id) ON DELETE CASCADE,
  author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT, reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  target_type TEXT NOT NULL CHECK(target_type IN ('post','comment','listing','user')),
  target_id INTEGER NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open'
    CHECK(status IN ('open','reviewing','resolved','dismissed')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, reviewed_by INTEGER REFERENCES users(id), reviewed_at TEXT
);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL, kind TEXT NOT NULL, message TEXT NOT NULL,
  target_type TEXT, target_id INTEGER, is_read INTEGER NOT NULL DEFAULT 0 CHECK(is_read IN (0,1)),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS animals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  animal_code TEXT NOT NULL UNIQUE, name TEXT NOT NULL, species TEXT NOT NULL,
  breed TEXT, date_of_birth TEXT, age_months INTEGER, gender TEXT CHECK(gender IN ('male','female','unknown')),
  color TEXT, weight_kg REAL, photo_path TEXT, notes TEXT, status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_vaccinations (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  vaccine_name TEXT NOT NULL, administered_on TEXT NOT NULL, next_due_on TEXT, batch_number TEXT,
  veterinarian_id INTEGER REFERENCES users(id), notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_medical_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  visit_date TEXT NOT NULL, diagnosis TEXT, treatment TEXT, veterinarian_id INTEGER REFERENCES users(id),
  clinic_name TEXT, cost REAL NOT NULL DEFAULT 0, document_path TEXT, notes TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_milk_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  record_date TEXT NOT NULL, session TEXT NOT NULL CHECK(session IN ('morning','evening')),
  quantity_litres REAL NOT NULL CHECK(quantity_litres >= 0), fat_percent REAL, snf_percent REAL,
  sale_rate REAL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(animal_id,record_date,session)
);
CREATE TABLE IF NOT EXISTS animal_feeding_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  fed_at TEXT NOT NULL, feed_name TEXT NOT NULL, quantity_kg REAL NOT NULL CHECK(quantity_kg >= 0),
  cost REAL NOT NULL DEFAULT 0, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_breeding_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL CHECK(event_type IN ('mating','insemination','pregnancy_check','other')),
  event_date TEXT NOT NULL, sire_details TEXT, result TEXT, next_check_date TEXT, veterinarian_id INTEGER REFERENCES users(id),
  notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_calving_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT, dam_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  calf_animal_id INTEGER REFERENCES animals(id) ON DELETE SET NULL, calving_date TEXT NOT NULL,
  calf_name TEXT, calf_gender TEXT, outcome TEXT, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS animal_documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
  owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, document_type TEXT NOT NULL,
  file_path TEXT NOT NULL, original_name TEXT, uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS veterinarian_profiles (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  qualification TEXT NOT NULL, registration_number TEXT, specialization TEXT,
  clinic_name TEXT, village TEXT, district TEXT, state TEXT, contact_phone TEXT,
  bio TEXT, verification_status TEXT NOT NULL DEFAULT 'pending'
    CHECK(verification_status IN ('pending','verified','rejected')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS veterinarian_availability (
  id INTEGER PRIMARY KEY AUTOINCREMENT, veterinarian_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  weekday INTEGER NOT NULL CHECK(weekday BETWEEN 0 AND 6), start_time TEXT NOT NULL, end_time TEXT NOT NULL,
  slot_minutes INTEGER NOT NULL DEFAULT 30, is_active INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS vet_appointments (
  id INTEGER PRIMARY KEY AUTOINCREMENT, farmer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  veterinarian_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  animal_id INTEGER REFERENCES animals(id) ON DELETE SET NULL, appointment_at TEXT NOT NULL,
  reason TEXT NOT NULL, mode TEXT NOT NULL DEFAULT 'in_person' CHECK(mode IN ('in_person','chat','video')),
  status TEXT NOT NULL DEFAULT 'requested' CHECK(status IN ('requested','accepted','rejected','rescheduled','cancelled','completed')),
  meeting_url TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS vet_consultation_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL REFERENCES vet_appointments(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, body TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS vet_medical_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL REFERENCES vet_appointments(id) ON DELETE CASCADE,
  veterinarian_id INTEGER NOT NULL REFERENCES users(id), animal_id INTEGER REFERENCES animals(id),
  report_text TEXT NOT NULL, prescription_path TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS vet_reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER NOT NULL UNIQUE REFERENCES vet_appointments(id) ON DELETE CASCADE,
  farmer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  veterinarian_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), review TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS emergency_vet_contacts (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, phone TEXT NOT NULL,
  village TEXT, district TEXT, state TEXT, specialization TEXT, is_verified INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS marketplace_listings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  listing_type TEXT NOT NULL CHECK(listing_type IN ('animal','product','equipment')),
  title TEXT NOT NULL, description TEXT, species TEXT, breed TEXT, age_months INTEGER,
  gender TEXT, price REAL NOT NULL CHECK(price >= 0), quantity REAL, location_village TEXT,
  location_district TEXT, location_state TEXT, photo_path TEXT, status TEXT NOT NULL DEFAULT 'active'
    CHECK(status IN ('active','inactive','sold','removed')), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS marketplace_wishlist (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  listing_id INTEGER NOT NULL REFERENCES marketplace_listings(id) ON DELETE CASCADE,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(user_id,listing_id)
);
CREATE TABLE IF NOT EXISTS marketplace_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL REFERENCES marketplace_listings(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  receiver_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS marketplace_listing_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL REFERENCES marketplace_listings(id) ON DELETE CASCADE,
  reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, reason TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS dairy_sales (
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sale_date TEXT NOT NULL, quantity_litres REAL NOT NULL CHECK(quantity_litres >= 0),
  fat_percent REAL, snf_percent REAL, rate_per_litre REAL NOT NULL DEFAULT 0,
  buyer_name TEXT, amount_paid REAL NOT NULL DEFAULT 0, notes TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS farm_expenses (
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expense_date TEXT NOT NULL, category TEXT NOT NULL, description TEXT,
  amount REAL NOT NULL CHECK(amount >= 0), animal_id INTEGER REFERENCES animals(id) ON DELETE SET NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS feed_purchases (
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purchase_date TEXT NOT NULL, feed_name TEXT NOT NULL, quantity_kg REAL NOT NULL,
  unit_cost REAL NOT NULL DEFAULT 0, supplier TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS farm_employees (
  id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL, phone TEXT, role_title TEXT, salary REAL NOT NULL DEFAULT 0,
  start_date TEXT, is_active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS farm_reminders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  animal_id INTEGER REFERENCES animals(id) ON DELETE CASCADE, reminder_type TEXT NOT NULL,
  title TEXT NOT NULL, details TEXT, due_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
    CHECK(status IN ('pending','completed','dismissed')), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS educational_resources (
  id INTEGER PRIMARY KEY AUTOINCREMENT, author_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  category TEXT NOT NULL, title TEXT NOT NULL, summary TEXT, body TEXT,
  source_url TEXT, document_path TEXT, status TEXT NOT NULL DEFAULT 'draft'
    CHECK(status IN ('draft','published','archived')), published_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS community_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL, description TEXT, event_type TEXT, venue TEXT, village TEXT, district TEXT,
  starts_at TEXT NOT NULL, ends_at TEXT, contact_phone TEXT,
  status TEXT NOT NULL DEFAULT 'published' CHECK(status IN ('draft','published','cancelled')),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS event_attendees (
  event_id INTEGER NOT NULL REFERENCES community_events(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(event_id,user_id)
);

CREATE INDEX IF NOT EXISTS idx_posts_created ON community_posts(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_posts_author ON community_posts(author_id);
CREATE INDEX IF NOT EXISTS idx_comments_post ON post_comments(post_id,created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id,is_read,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_animals_owner ON animals(owner_id,created_at DESC);
CREATE INDEX IF NOT EXISTS idx_vaccination_due ON animal_vaccinations(next_due_on);
CREATE INDEX IF NOT EXISTS idx_milk_date ON animal_milk_records(record_date,animal_id);
CREATE INDEX IF NOT EXISTS idx_vet_search ON veterinarian_profiles(district,specialization,verification_status);
CREATE INDEX IF NOT EXISTS idx_appointments_vet_date ON vet_appointments(veterinarian_id,appointment_at);
CREATE INDEX IF NOT EXISTS idx_market_search ON marketplace_listings(listing_type,status,location_district,breed,price);
CREATE INDEX IF NOT EXISTS idx_reminders_due ON farm_reminders(user_id,status,due_at);
CREATE INDEX IF NOT EXISTS idx_events_date ON community_events(status,starts_at);
