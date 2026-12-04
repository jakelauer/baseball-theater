CREATE TABLE "ai_alerts" (
	"month" text NOT NULL,
	"kind" text NOT NULL,
	"sent_at" text NOT NULL,
	CONSTRAINT "ai_alerts_month_kind_pk" PRIMARY KEY("month","kind"),
	CONSTRAINT "ai_alerts_kind" CHECK ("ai_alerts"."kind" IN ('alert', 'stopped'))
);
--> statement-breakpoint
CREATE TABLE "ai_failure_days" (
	"day" text PRIMARY KEY NOT NULL,
	"sent_at" text NOT NULL
);
--> statement-breakpoint
CREATE TABLE "ai_items" (
	"id" text PRIMARY KEY NOT NULL,
	"key" text NOT NULL,
	"job" text NOT NULL,
	"subject" text NOT NULL,
	"source_version" text NOT NULL,
	"prompt_version" text NOT NULL,
	"writer_model" text NOT NULL,
	"checker_model" text NOT NULL,
	"facts" jsonb NOT NULL,
	"facts_hash" text NOT NULL,
	"verdict" text NOT NULL,
	"verdict_at" text NOT NULL,
	"attempts" integer NOT NULL,
	"published" text,
	"cost_usd" double precision NOT NULL,
	"correction_text" text,
	"correction_note" text,
	"corrected_at" text,
	CONSTRAINT "ai_items_verdict" CHECK ("ai_items"."verdict" IN ('verified', 'failed', 'budget_stopped', 'retryable'))
);
--> statement-breakpoint
CREATE TABLE "ai_markers" (
	"name" text NOT NULL,
	"day" text NOT NULL,
	CONSTRAINT "ai_markers_name_day_pk" PRIMARY KEY("name","day")
);
--> statement-breakpoint
CREATE TABLE "ai_rounds" (
	"item_id" text NOT NULL,
	"seq" integer NOT NULL,
	"kind" text NOT NULL,
	"model" text NOT NULL,
	"draft" text,
	"rule_errors" jsonb NOT NULL,
	"agent_errors" jsonb NOT NULL,
	"usage" jsonb NOT NULL,
	"cost_usd" double precision NOT NULL,
	"at" text NOT NULL,
	"failure" text,
	CONSTRAINT "ai_rounds_item_id_seq_pk" PRIMARY KEY("item_id","seq")
);
--> statement-breakpoint
CREATE TABLE "ai_spend" (
	"id" text PRIMARY KEY NOT NULL,
	"month" text NOT NULL,
	"amount" double precision NOT NULL,
	"actual" double precision,
	"mode" text NOT NULL,
	"reserved_at" text NOT NULL,
	"settled_at" text,
	CONSTRAINT "ai_spend_mode" CHECK ("ai_spend"."mode" IN ('immediate', 'batch'))
);
--> statement-breakpoint
CREATE TABLE "ai_spend_months" (
	"month" text PRIMARY KEY NOT NULL,
	"used" double precision NOT NULL,
	CONSTRAINT "ai_spend_months_month_format" CHECK ("ai_spend_months"."month" ~ '^[0-9]{4}-[0-9]{2}$')
);
--> statement-breakpoint
ALTER TABLE "ai_rounds" ADD CONSTRAINT "ai_rounds_item_id_ai_items_id_fk" FOREIGN KEY ("item_id") REFERENCES "public"."ai_items"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE UNIQUE INDEX "ai_items_key" ON "ai_items" USING btree ("key");--> statement-breakpoint
CREATE INDEX "ai_items_verdict_at" ON "ai_items" USING btree ("verdict_at");--> statement-breakpoint
CREATE INDEX "ai_spend_month" ON "ai_spend" USING btree ("month");