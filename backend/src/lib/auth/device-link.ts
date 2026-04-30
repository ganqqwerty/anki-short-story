import "server-only";

import { randomBytes, randomUUID } from "node:crypto";

import { desc, eq } from "drizzle-orm";

import { getEnv } from "@/env";
import {
  hashOpaqueToken,
  issueApiSession,
  revokeRefreshSessionById,
  type ApiSessionBundle,
  type SessionContext,
} from "@/lib/auth/api-tokens";
import { getDb } from "@/lib/db/client";
import { deviceLinks } from "@/lib/db/schema";

const DEVICE_LINK_EXPIRY_MS = 10 * 60 * 1000;
const POLL_INTERVAL_SECONDS = 5;
const USER_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";

export type DevicePollResult =
  | { expiresAt: string; pollIntervalSec: number; state: "pending" }
  | ({ state: "approved" } & ApiSessionBundle)
  | { code: string; message: string; state: "error" };

export function normalizeUserCode(raw: string): string {
  return raw.replace(/[^A-Za-z0-9]/g, "").toUpperCase();
}

function formatUserCode(raw: string): string {
  return `${raw.slice(0, 4)}-${raw.slice(4, 8)}`;
}

function createDeviceCode(): string {
  return randomBytes(32).toString("base64url");
}

function createUserCode(): string {
  let value = "";
  for (let index = 0; index < 8; index += 1) {
    const offset = Math.floor(Math.random() * USER_CODE_ALPHABET.length);
    value += USER_CODE_ALPHABET[offset];
  }
  return value;
}

async function createUniqueUserCode(): Promise<string> {
  const db = getDb();
  for (let attempt = 0; attempt < 5; attempt += 1) {
    const candidate = createUserCode();
    const [existing] = await db
      .select({ id: deviceLinks.id })
      .from(deviceLinks)
      .where(eq(deviceLinks.userCode, candidate))
      .limit(1);

    if (!existing) {
      return candidate;
    }
  }

  throw new Error("Could not allocate a unique device link user code.");
}

function getVerificationUrl(userCode: string): string {
  const url = new URL("/link-device", getEnv().AUTH_URL);
  url.searchParams.set("user_code", formatUserCode(userCode));
  return url.toString();
}

export async function startDeviceLink(): Promise<{
  deviceCode: string;
  expiresAt: string;
  pollIntervalSec: number;
  userCode: string;
  verificationUrl: string;
}> {
  const db = getDb();
  const deviceCode = createDeviceCode();
  const userCode = await createUniqueUserCode();
  const expiresAt = new Date(Date.now() + DEVICE_LINK_EXPIRY_MS);

  await db.insert(deviceLinks).values({
    id: randomUUID(),
    deviceCodeHash: hashOpaqueToken(deviceCode),
    userCode,
    expiresAt,
  });

  return {
    deviceCode,
    expiresAt: expiresAt.toISOString(),
    pollIntervalSec: POLL_INTERVAL_SECONDS,
    userCode: formatUserCode(userCode),
    verificationUrl: getVerificationUrl(userCode),
  };
}

export async function approveDeviceLinkForUser(
  userId: string,
  rawUserCode: string,
): Promise<{ message: string; ok: boolean }> {
  const db = getDb();
  const userCode = normalizeUserCode(rawUserCode);

  const [deviceLink] = await db
    .select()
    .from(deviceLinks)
    .where(eq(deviceLinks.userCode, userCode))
    .orderBy(desc(deviceLinks.createdAt))
    .limit(1);

  if (!deviceLink) {
    return { message: "We could not find that device link code.", ok: false };
  }

  if (deviceLink.expiresAt.getTime() <= Date.now()) {
    await db
      .update(deviceLinks)
      .set({
        status: "expired",
        updatedAt: new Date(),
      })
      .where(eq(deviceLinks.id, deviceLink.id));
    return { message: "That device link code has expired. Start again from Anki.", ok: false };
  }

  if (deviceLink.status === "consumed") {
    return { message: "That device link has already been completed.", ok: false };
  }

  if (deviceLink.status === "approved" && deviceLink.userId === userId) {
    return { message: "This device is already approved. Return to Anki to finish sign in.", ok: true };
  }

  await db
    .update(deviceLinks)
    .set({
      approvedAt: new Date(),
      status: "approved",
      updatedAt: new Date(),
      userId,
    })
    .where(eq(deviceLinks.id, deviceLink.id));

  return { message: "Device approved. Return to Anki to finish sign in.", ok: true };
}

export async function pollDeviceLink(
  deviceCode: string,
  context: SessionContext = {},
): Promise<DevicePollResult> {
  const db = getDb();
  const [deviceLink] = await db
    .select()
    .from(deviceLinks)
    .where(eq(deviceLinks.deviceCodeHash, hashOpaqueToken(deviceCode)))
    .limit(1);

  if (!deviceLink) {
    return {
      code: "invalid_device_code",
      message: "The device code is unknown.",
      state: "error",
    };
  }

  if (deviceLink.expiresAt.getTime() <= Date.now()) {
    await db
      .update(deviceLinks)
      .set({
        status: "expired",
        updatedAt: new Date(),
      })
      .where(eq(deviceLinks.id, deviceLink.id));

    return {
      code: "expired_device_code",
      message: "The device code has expired.",
      state: "error",
    };
  }

  if (deviceLink.status === "pending") {
    return {
      expiresAt: deviceLink.expiresAt.toISOString(),
      pollIntervalSec: POLL_INTERVAL_SECONDS,
      state: "pending",
    };
  }

  if (!deviceLink.userId) {
    return {
      code: "invalid_device_state",
      message: "This device link is missing a user.",
      state: "error",
    };
  }

  if (deviceLink.status === "consumed") {
    return {
      code: "device_code_already_used",
      message: "This device code has already been used.",
      state: "error",
    };
  }

  const session = await issueApiSession(deviceLink.userId, {
    deviceLinkId: deviceLink.id,
    ipAddress: context.ipAddress,
    userAgent: context.userAgent,
  });

  const updated = await db
    .update(deviceLinks)
    .set({
      consumedAt: new Date(),
      status: "consumed",
      updatedAt: new Date(),
    })
    .where(eq(deviceLinks.id, deviceLink.id))
    .returning({ id: deviceLinks.id });

  if (updated.length === 0) {
    await revokeRefreshSessionById(session.refreshSessionId, "device_link_race");
    return {
      code: "device_code_already_used",
      message: "This device code has already been used.",
      state: "error",
    };
  }

  return {
    ...session,
    state: "approved",
  };
}

