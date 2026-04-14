import "server-only";

import { eq } from "drizzle-orm";

import { getEnv } from "@/env";
import { getDb } from "@/lib/db/client";
import { schematicCustomers, users } from "@/lib/db/schema";
import { getSchematicClient, hasSchematicConfiguration } from "@/lib/schematic/client";

export interface SchematicCustomerRecord {
  companyId: string;
  companyLookupKey: string;
}

export async function ensureSchematicCustomer(
  userId: string,
): Promise<SchematicCustomerRecord | null> {
  const db = getDb();
  const [existing] = await db
    .select()
    .from(schematicCustomers)
    .where(eq(schematicCustomers.userId, userId))
    .limit(1);

  if (existing) {
    return {
      companyId: existing.companyId,
      companyLookupKey: existing.companyLookupKey,
    };
  }

  if (!hasSchematicConfiguration()) {
    return null;
  }

  const [user] = await db
    .select()
    .from(users)
    .where(eq(users.id, userId))
    .limit(1);

  if (!user) {
    throw new Error("User not found.");
  }

  const env = getEnv();
  const companyLookupKey = user.id;
  const response = await getSchematicClient().companies.upsertCompany({
    keys: {
      [env.SCHEMATIC_COMPANY_KEY_NAME]: companyLookupKey,
    },
    lastSeenAt: new Date(),
    name: user.name ?? user.email,
    traits: {
      app_user_id: user.id,
      email: user.email,
    },
  });

  const company = {
    companyId: response.data.id,
    companyLookupKey,
  };

  await db.insert(schematicCustomers).values({
    id: crypto.randomUUID(),
    userId,
    companyId: company.companyId,
    companyLookupKey: company.companyLookupKey,
  }).onConflictDoUpdate({
    target: schematicCustomers.userId,
    set: {
      companyId: company.companyId,
      companyLookupKey: company.companyLookupKey,
      updatedAt: new Date(),
    },
  });

  return company;
}

export async function issueSchematicTemporaryAccessToken(
  userId: string,
): Promise<string | null> {
  const company = await ensureSchematicCustomer(userId);
  if (!company) {
    return null;
  }

  const env = getEnv();
  const response = await getSchematicClient().accesstokens.issueTemporaryAccessToken({
    lookup: {
      [env.SCHEMATIC_COMPANY_KEY_NAME]: company.companyLookupKey,
    },
  });

  return "token" in response.data ? (response.data.token ?? null) : null;
}
