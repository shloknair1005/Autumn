-- Migration 0003_ingest.sql: add transcript and sources columns to jobs table
ALTER TABLE jobs ADD COLUMN transcript TEXT DEFAULT '';
ALTER TABLE jobs ADD COLUMN sources TEXT DEFAULT '[]';
