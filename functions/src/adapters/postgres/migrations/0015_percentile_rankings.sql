-- S237: BT's own percentile rankings: per season, player and metric, BT's value and its percentile 1–100
-- (`player_percentiles`, keyed (season, person_id, metric)), the ranking's state per season (`player_percentile_rankings`,
-- the facts watermark it ranked and when, a format CHECK on each instant), and each batter's and pitcher's barrel count
-- by MLB's rule in S233's facts (`player_game_facts.barrels`, a constant default, so no stored row is rewritten).
-- MLB-derived figures; no user data.
CREATE TABLE "player_percentile_rankings" (
	"season" integer PRIMARY KEY NOT NULL,
	"watermark" text NOT NULL,
	"ranked_at" text NOT NULL,
	CONSTRAINT "player_percentile_rankings_watermark_instant" CHECK ("player_percentile_rankings"."watermark" ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$'),
	CONSTRAINT "player_percentile_rankings_ranked_at_instant" CHECK ("player_percentile_rankings"."ranked_at" ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$')
);
--> statement-breakpoint
CREATE TABLE "player_percentiles" (
	"season" integer NOT NULL,
	"person_id" integer NOT NULL,
	"metric" text NOT NULL,
	"value" double precision NOT NULL,
	"percentile" integer NOT NULL,
	CONSTRAINT "player_percentiles_season_person_id_metric_pk" PRIMARY KEY("season","person_id","metric"),
	CONSTRAINT "player_percentiles_percentile" CHECK ("player_percentiles"."percentile" BETWEEN 1 AND 100)
);
--> statement-breakpoint
ALTER TABLE "player_game_facts" ADD COLUMN "barrels" integer DEFAULT 0 NOT NULL;