-- The tables in DESIGN.md §3.1.

CREATE TABLE companies (
  id             integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name           text NOT NULL,
  ats            text NOT NULL CHECK (ats IN ('greenhouse', 'lever', 'ashby')),
  token          text NOT NULL,
  region         text NOT NULL DEFAULT 'us' CHECK (region IN ('us', 'eu')),
  last_job_count integer,            -- from the last successful fetch; drives the 0-jobs guard
  baseline_at    timestamptz,        -- first successful fetch; NULL means the next one is the first run
  UNIQUE (ats, token)
);

CREATE TABLE runs (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  started_at       timestamptz NOT NULL,
  finished_at      timestamptz,
  status           text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'ok', 'partial', 'failed')),
  company_failures jsonb NOT NULL DEFAULT '{}'   -- company id -> reason
);

CREATE TABLE postings (
  id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  company_id        integer NOT NULL REFERENCES companies,
  external_id       text NOT NULL,
  title             text NOT NULL,
  title_normalized  text NOT NULL,
  url               text NOT NULL,
  location_raw      text NOT NULL,
  location_key      text NOT NULL,       -- cleaned raw string, used only by the repost rule
  location_buckets  text[] NOT NULL CHECK (cardinality(location_buckets) > 0),
  family            text NOT NULL,
  level             text NOT NULL,
  published_at      timestamptz,
  first_seen_at     timestamptz NOT NULL,
  first_seen_run_id bigint NOT NULL REFERENCES runs,
  last_seen_at      timestamptz NOT NULL,
  missed_runs       integer NOT NULL DEFAULT 0,
  closed_at         timestamptz,
  is_baseline       boolean NOT NULL DEFAULT false,  -- true = already old on the company's first run, never sent
  repost_of         bigint REFERENCES postings,
  UNIQUE (company_id, external_id)
);
CREATE INDEX postings_first_seen ON postings (first_seen_at);
CREATE INDEX postings_repost_key ON postings (company_id, title_normalized, location_key);

CREATE TABLE subscribers (
  id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email           text UNIQUE,           -- cleared on unsubscribe
  email_hash      text NOT NULL UNIQUE,  -- HMAC-SHA256 with a key from Actions secrets
  confirmed_at    timestamptz,
  unsubscribed_at timestamptz,
  CHECK ((unsubscribed_at IS NULL) = (email IS NOT NULL))
);

CREATE TABLE filters (
  subscriber_id integer PRIMARY KEY REFERENCES subscribers,
  families      text[] NOT NULL,
  levels        text[] NOT NULL,
  buckets       text[] NOT NULL
);

CREATE TABLE sends (
  id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  subscriber_id   integer NOT NULL REFERENCES subscribers,
  digest_date     date NOT NULL,         -- Eastern time
  slot            text NOT NULL CHECK (slot IN ('09:30', '16:30')),
  idempotency_key text NOT NULL UNIQUE,
  window_end      timestamptz NOT NULL,  -- the next digest starts here
  posting_ids     bigint[] NOT NULL,
  subject         text NOT NULL,
  html_body       text NOT NULL,
  text_body       text NOT NULL,
  status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'dropped', 'empty')),
  created_at      timestamptz NOT NULL,
  sent_at         timestamptz,
  CHECK ((status = 'sent') = (sent_at IS NOT NULL)),
  UNIQUE (subscriber_id, digest_date, slot)
);

CREATE TABLE clicks (                    -- stays empty until there is a web app
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  subscriber_id integer NOT NULL REFERENCES subscribers,
  posting_id    bigint NOT NULL REFERENCES postings,
  clicked_at    timestamptz NOT NULL
);
