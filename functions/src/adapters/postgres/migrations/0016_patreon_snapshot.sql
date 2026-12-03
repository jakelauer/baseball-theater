-- S298: the Patreon members snapshot, read once with the creator's token before the owner retires the tiers. patreon_members:
-- one row per campaign member who ever paid (personal, ADR-028: BT database: Patreon members snapshot), deleted once S259
-- claims it or once it ages out (PATREON_SNAPSHOT_RETENTION_DAYS), by the read-time index. patreon_snapshot: the read's
-- progress and completion record, one row: a cursor, counts, times, a refusal's status and a digest of the credentials it
-- refused (never the token or campaign id); no member's data.
CREATE TABLE "patreon_members" (
	"patreon_user_id" text PRIMARY KEY NOT NULL,
	"tiers" jsonb NOT NULL,
	"patron_status" text,
	"campaign_lifetime_support_cents" integer NOT NULL,
	"pledge_relationship_start" text,
	"read_at" text NOT NULL
);
--> statement-breakpoint
CREATE TABLE "patreon_snapshot" (
	"id" integer PRIMARY KEY NOT NULL,
	"cursor" text,
	"completed_at" text,
	"member_count" integer,
	"not_before" text,
	"refused_status" integer,
	"refused_fingerprint" text,
	CONSTRAINT "patreon_snapshot_one_row" CHECK ("patreon_snapshot"."id" = 1)
);
--> statement-breakpoint
CREATE INDEX "patreon_members_read_at" ON "patreon_members" USING btree ("read_at");