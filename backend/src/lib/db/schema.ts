import {
  index,
  integer,
  jsonb,
  pgEnum,
  pgTable,
  primaryKey,
  text,
  timestamp,
  uniqueIndex,
} from "drizzle-orm/pg-core";

export const deviceLinkStatusEnum = pgEnum("device_link_status", [
  "pending",
  "approved",
  "consumed",
  "expired",
]);

export const refreshSessionStatusEnum = pgEnum("refresh_session_status", [
  "active",
  "rotated",
  "revoked",
  "expired",
]);

export const llmRequestStatusEnum = pgEnum("llm_request_status", [
  "processing",
  "succeeded",
  "failed",
]);

export const meterEventStatusEnum = pgEnum("meter_event_status", [
  "pending",
  "submitted",
  "failed",
]);

export const users = pgTable(
  "users",
  {
    id: text("id").primaryKey(),
    name: text("name"),
    email: text("email").notNull(),
    emailVerified: timestamp("email_verified", { withTimezone: true }),
    image: text("image"),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => ({
    emailUnique: uniqueIndex("users_email_unique").on(table.email),
  }),
);

export const authAccounts = pgTable(
  "auth_accounts",
  {
    userId: text("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    type: text("type").notNull(),
    provider: text("provider").notNull(),
    providerAccountId: text("provider_account_id").notNull(),
    refresh_token: text("refresh_token"),
    access_token: text("access_token"),
    expires_at: integer("expires_at"),
    token_type: text("token_type"),
    scope: text("scope"),
    id_token: text("id_token"),
    session_state: text("session_state"),
  },
  (table) => ({
    providerPk: primaryKey({
      name: "auth_accounts_provider_provider_account_id_pk",
      columns: [table.provider, table.providerAccountId],
    }),
    userIdx: index("auth_accounts_user_id_idx").on(table.userId),
  }),
);

export const verificationTokens = pgTable(
  "verification_tokens",
  {
    identifier: text("identifier").notNull(),
    token: text("token").notNull(),
    expires: timestamp("expires", { withTimezone: true }).notNull(),
  },
  (table) => ({
    verificationTokenPk: primaryKey({
      name: "verification_tokens_identifier_token_pk",
      columns: [table.identifier, table.token],
    }),
  }),
);

export const deviceLinks = pgTable(
  "device_links",
  {
    id: text("id").primaryKey(),
    deviceCodeHash: text("device_code_hash").notNull(),
    userCode: text("user_code").notNull(),
    status: deviceLinkStatusEnum("status").notNull().default("pending"),
    userId: text("user_id").references(() => users.id, { onDelete: "cascade" }),
    expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
    approvedAt: timestamp("approved_at", { withTimezone: true }),
    consumedAt: timestamp("consumed_at", { withTimezone: true }),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => ({
    deviceCodeHashUnique: uniqueIndex("device_links_device_code_hash_unique").on(
      table.deviceCodeHash,
    ),
    userCodeUnique: uniqueIndex("device_links_user_code_unique").on(table.userCode),
    userIdx: index("device_links_user_id_idx").on(table.userId),
  }),
);

export const refreshSessions = pgTable(
  "refresh_sessions",
  {
    id: text("id").primaryKey(),
    userId: text("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    deviceLinkId: text("device_link_id").references(() => deviceLinks.id, {
      onDelete: "set null",
    }),
    tokenHash: text("token_hash").notNull(),
    status: refreshSessionStatusEnum("status").notNull().default("active"),
    userAgent: text("user_agent"),
    ipAddress: text("ip_address"),
    expiresAt: timestamp("expires_at", { withTimezone: true }).notNull(),
    lastUsedAt: timestamp("last_used_at", { withTimezone: true }),
    revokedAt: timestamp("revoked_at", { withTimezone: true }),
    revokedReason: text("revoked_reason"),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => ({
    tokenHashUnique: uniqueIndex("refresh_sessions_token_hash_unique").on(table.tokenHash),
    userIdx: index("refresh_sessions_user_id_idx").on(table.userId),
    statusIdx: index("refresh_sessions_status_idx").on(table.status),
  }),
);

export const llmRequests = pgTable(
  "llm_requests",
  {
    id: text("id").primaryKey(),
    userId: text("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    requestId: text("request_id").notNull(),
    modelKey: text("model_key").notNull(),
    provider: text("provider").notNull(),
    upstreamModel: text("upstream_model").notNull(),
    status: llmRequestStatusEnum("status").notNull().default("processing"),
    metadata: jsonb("metadata").$type<Record<string, unknown>>(),
    responseContent: text("response_content"),
    structuredContent: jsonb("structured_content").$type<unknown>(),
    inputTokens: integer("input_tokens"),
    outputTokens: integer("output_tokens"),
    totalTokens: integer("total_tokens"),
    creditsCharged: text("credits_charged"),
    errorCode: text("error_code"),
    errorMessage: text("error_message"),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
    finishedAt: timestamp("finished_at", { withTimezone: true }),
  },
  (table) => ({
    requestUnique: uniqueIndex("llm_requests_user_request_id_unique").on(
      table.userId,
      table.requestId,
    ),
    userIdx: index("llm_requests_user_id_idx").on(table.userId),
    statusIdx: index("llm_requests_status_idx").on(table.status),
  }),
);

export const meterEvents = pgTable(
  "meter_events",
  {
    id: text("id").primaryKey(),
    requestId: text("request_id").notNull(),
    userId: text("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    eventName: text("event_name").notNull(),
    quantity: text("quantity").notNull(),
    status: meterEventStatusEnum("status").notNull().default("pending"),
    schematicEventId: text("schematic_event_id"),
    errorMessage: text("error_message"),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => ({
    requestUnique: uniqueIndex("meter_events_user_request_id_unique").on(
      table.userId,
      table.requestId,
    ),
    userIdx: index("meter_events_user_id_idx").on(table.userId),
  }),
);

export const schematicCustomers = pgTable(
  "schematic_customers",
  {
    id: text("id").primaryKey(),
    userId: text("user_id")
      .notNull()
      .references(() => users.id, { onDelete: "cascade" }),
    companyId: text("company_id").notNull(),
    companyLookupKey: text("company_lookup_key").notNull(),
    createdAt: timestamp("created_at", { withTimezone: true }).defaultNow().notNull(),
    updatedAt: timestamp("updated_at", { withTimezone: true }).defaultNow().notNull(),
  },
  (table) => ({
    userUnique: uniqueIndex("schematic_customers_user_id_unique").on(table.userId),
    companyUnique: uniqueIndex("schematic_customers_company_id_unique").on(table.companyId),
    lookupUnique: uniqueIndex("schematic_customers_company_lookup_key_unique").on(
      table.companyLookupKey,
    ),
  }),
);
