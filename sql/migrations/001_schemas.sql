-- Three layers, one schema each.
-- raw:      data exactly as it arrived (never edited).
-- staging:  cleaned and typed data.
-- features: model inputs computed with SQL window functions.
-- IF NOT EXISTS makes this file safe to run more than once.
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS features;
