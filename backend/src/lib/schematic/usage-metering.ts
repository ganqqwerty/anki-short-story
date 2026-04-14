import "server-only";

import { and, eq } from "drizzle-orm";

import { getEnv } from "@/env";
import { getDb } from "@/lib/db/client";
import { meterEvents } from "@/lib/db/schema";
import { getSchematicClient, hasSchematicConfiguration } from "@/lib/schematic/client";
import { ensureSchematicCustomer } from "@/lib/schematic/customer";

export async function meterManagedCreditUsage(input: {
  creditsCharged: number;
  modelKey: string;
  provider: string;
  requestId: string;
  usage: { inputTokens: number; outputTokens: number; totalTokens: number };
  userId: string;
}): Promise<void> {
  const db = getDb();
  const [existing] = await db
    .select()
    .from(meterEvents)
    .where(
      and(eq(meterEvents.userId, input.userId), eq(meterEvents.requestId, input.requestId)),
    )
    .limit(1);

  if (existing?.status === "submitted") {
    return;
  }

  if (!hasSchematicConfiguration()) {
    await db
      .insert(meterEvents)
      .values({
        id: crypto.randomUUID(),
        requestId: input.requestId,
        userId: input.userId,
        eventName: getEnv().SCHEMATIC_CREDIT_EVENT_NAME,
        quantity: input.creditsCharged.toFixed(2),
        status: "failed",
        errorMessage: "Schematic is not configured.",
      })
      .onConflictDoUpdate({
        target: [meterEvents.userId, meterEvents.requestId],
        set: {
          errorMessage: "Schematic is not configured.",
          status: "failed",
          updatedAt: new Date(),
        },
      });
    return;
  }

  const company = await ensureSchematicCustomer(input.userId);
  if (!company) {
    return;
  }

  try {
    const env = getEnv();
    const response = await getSchematicClient().events.createEvent({
      body: {
        company: {
          [env.SCHEMATIC_COMPANY_KEY_NAME]: company.companyLookupKey,
        },
        event: env.SCHEMATIC_CREDIT_EVENT_NAME,
        quantity: input.creditsCharged,
        traits: {
          input_tokens: input.usage.inputTokens,
          model_key: input.modelKey,
          output_tokens: input.usage.outputTokens,
          provider: input.provider,
          request_id: input.requestId,
          total_tokens: input.usage.totalTokens,
        },
      },
      eventType: "track",
      sentAt: new Date(),
    });

    await db
      .insert(meterEvents)
      .values({
        id: crypto.randomUUID(),
        requestId: input.requestId,
        userId: input.userId,
        eventName: env.SCHEMATIC_CREDIT_EVENT_NAME,
        quantity: input.creditsCharged.toFixed(2),
        schematicEventId: response.data.eventId ?? null,
        status: "submitted",
      })
      .onConflictDoUpdate({
        target: [meterEvents.userId, meterEvents.requestId],
        set: {
          errorMessage: null,
          quantity: input.creditsCharged.toFixed(2),
          schematicEventId: response.data.eventId ?? null,
          status: "submitted",
          updatedAt: new Date(),
        },
      });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Unknown metering error.";
    await db
      .insert(meterEvents)
      .values({
        id: crypto.randomUUID(),
        requestId: input.requestId,
        userId: input.userId,
        eventName: getEnv().SCHEMATIC_CREDIT_EVENT_NAME,
        quantity: input.creditsCharged.toFixed(2),
        status: "failed",
        errorMessage: message,
      })
      .onConflictDoUpdate({
        target: [meterEvents.userId, meterEvents.requestId],
        set: {
          errorMessage: message,
          status: "failed",
          updatedAt: new Date(),
        },
      });
  }
}
