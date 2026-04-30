CREATE TYPE "public"."device_link_status" AS ENUM('pending', 'approved', 'consumed', 'expired');--> statement-breakpoint
CREATE TYPE "public"."llm_request_status" AS ENUM('processing', 'succeeded', 'failed');--> statement-breakpoint
CREATE TYPE "public"."meter_event_status" AS ENUM('pending', 'submitted', 'failed');--> statement-breakpoint
CREATE TYPE "public"."refresh_session_status" AS ENUM('active', 'rotated', 'revoked', 'expired');--> statement-breakpoint
CREATE TABLE "auth_accounts" (
	"user_id" text NOT NULL,
	"type" text NOT NULL,
	"provider" text NOT NULL,
	"provider_account_id" text NOT NULL,
	"refresh_token" text,
	"access_token" text,
	"expires_at" integer,
	"token_type" text,
	"scope" text,
	"id_token" text,
	"session_state" text,
	CONSTRAINT "auth_accounts_provider_provider_account_id_pk" PRIMARY KEY("provider","provider_account_id")
);
--> statement-breakpoint
CREATE TABLE "device_links" (
	"id" text PRIMARY KEY NOT NULL,
	"device_code_hash" text NOT NULL,
	"user_code" text NOT NULL,
	"status" "device_link_status" DEFAULT 'pending' NOT NULL,
	"user_id" text,
	"expires_at" timestamp with time zone NOT NULL,
	"approved_at" timestamp with time zone,
	"consumed_at" timestamp with time zone,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "llm_requests" (
	"id" text PRIMARY KEY NOT NULL,
	"user_id" text NOT NULL,
	"request_id" text NOT NULL,
	"model_key" text NOT NULL,
	"provider" text NOT NULL,
	"upstream_model" text NOT NULL,
	"status" "llm_request_status" DEFAULT 'processing' NOT NULL,
	"metadata" jsonb,
	"response_content" text,
	"structured_content" jsonb,
	"input_tokens" integer,
	"output_tokens" integer,
	"total_tokens" integer,
	"credits_charged" text,
	"error_code" text,
	"error_message" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL,
	"finished_at" timestamp with time zone
);
--> statement-breakpoint
CREATE TABLE "meter_events" (
	"id" text PRIMARY KEY NOT NULL,
	"request_id" text NOT NULL,
	"user_id" text NOT NULL,
	"event_name" text NOT NULL,
	"quantity" text NOT NULL,
	"status" "meter_event_status" DEFAULT 'pending' NOT NULL,
	"schematic_event_id" text,
	"error_message" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "refresh_sessions" (
	"id" text PRIMARY KEY NOT NULL,
	"user_id" text NOT NULL,
	"device_link_id" text,
	"token_hash" text NOT NULL,
	"status" "refresh_session_status" DEFAULT 'active' NOT NULL,
	"user_agent" text,
	"ip_address" text,
	"expires_at" timestamp with time zone NOT NULL,
	"last_used_at" timestamp with time zone,
	"revoked_at" timestamp with time zone,
	"revoked_reason" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "schematic_customers" (
	"id" text PRIMARY KEY NOT NULL,
	"user_id" text NOT NULL,
	"company_id" text NOT NULL,
	"company_lookup_key" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "users" (
	"id" text PRIMARY KEY NOT NULL,
	"name" text,
	"email" text NOT NULL,
	"email_verified" timestamp with time zone,
	"image" text,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL,
	"updated_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "verification_tokens" (
	"identifier" text NOT NULL,
	"token" text NOT NULL,
	"expires" timestamp with time zone NOT NULL,
	CONSTRAINT "verification_tokens_identifier_token_pk" PRIMARY KEY("identifier","token")
);
--> statement-breakpoint
ALTER TABLE "auth_accounts" ADD CONSTRAINT "auth_accounts_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "device_links" ADD CONSTRAINT "device_links_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "llm_requests" ADD CONSTRAINT "llm_requests_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "meter_events" ADD CONSTRAINT "meter_events_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "refresh_sessions" ADD CONSTRAINT "refresh_sessions_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "refresh_sessions" ADD CONSTRAINT "refresh_sessions_device_link_id_device_links_id_fk" FOREIGN KEY ("device_link_id") REFERENCES "public"."device_links"("id") ON DELETE set null ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "schematic_customers" ADD CONSTRAINT "schematic_customers_user_id_users_id_fk" FOREIGN KEY ("user_id") REFERENCES "public"."users"("id") ON DELETE cascade ON UPDATE no action;--> statement-breakpoint
CREATE INDEX "auth_accounts_user_id_idx" ON "auth_accounts" USING btree ("user_id");--> statement-breakpoint
CREATE UNIQUE INDEX "device_links_device_code_hash_unique" ON "device_links" USING btree ("device_code_hash");--> statement-breakpoint
CREATE UNIQUE INDEX "device_links_user_code_unique" ON "device_links" USING btree ("user_code");--> statement-breakpoint
CREATE INDEX "device_links_user_id_idx" ON "device_links" USING btree ("user_id");--> statement-breakpoint
CREATE UNIQUE INDEX "llm_requests_user_request_id_unique" ON "llm_requests" USING btree ("user_id","request_id");--> statement-breakpoint
CREATE INDEX "llm_requests_user_id_idx" ON "llm_requests" USING btree ("user_id");--> statement-breakpoint
CREATE INDEX "llm_requests_status_idx" ON "llm_requests" USING btree ("status");--> statement-breakpoint
CREATE UNIQUE INDEX "meter_events_user_request_id_unique" ON "meter_events" USING btree ("user_id","request_id");--> statement-breakpoint
CREATE INDEX "meter_events_user_id_idx" ON "meter_events" USING btree ("user_id");--> statement-breakpoint
CREATE UNIQUE INDEX "refresh_sessions_token_hash_unique" ON "refresh_sessions" USING btree ("token_hash");--> statement-breakpoint
CREATE INDEX "refresh_sessions_user_id_idx" ON "refresh_sessions" USING btree ("user_id");--> statement-breakpoint
CREATE INDEX "refresh_sessions_status_idx" ON "refresh_sessions" USING btree ("status");--> statement-breakpoint
CREATE UNIQUE INDEX "schematic_customers_user_id_unique" ON "schematic_customers" USING btree ("user_id");--> statement-breakpoint
CREATE UNIQUE INDEX "schematic_customers_company_id_unique" ON "schematic_customers" USING btree ("company_id");--> statement-breakpoint
CREATE UNIQUE INDEX "schematic_customers_company_lookup_key_unique" ON "schematic_customers" USING btree ("company_lookup_key");--> statement-breakpoint
CREATE UNIQUE INDEX "users_email_unique" ON "users" USING btree ("email");