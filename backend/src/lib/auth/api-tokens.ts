import "server-only";

import { createHash, randomBytes, randomUUID } from "node:crypto";

import { and, eq, gt, isNull } from "drizzle-orm";
import { jwtVerify, SignJWT } from "jose";

import { getEnv } from "@/env";
import { getDb } from "@/lib/db/client";
import { refreshSessions } from "@/lib/db/schema";

const ACCESS_TOKEN_AUDIENCE = "anki-short-story-managed-api";
const ACCESS_TOKEN_ISSUER = "anki-short-story-backend";
const ACCESS_TOKEN_LIFETIME_SECONDS = 15 * 60;
const REFRESH_TOKEN_LIFETIME_SECONDS = 30 * 24 * 60 * 60;

export interface SessionContext {
  deviceLinkId?: string | null;
  ipAddress?: string | null;
  userAgent?: string | null;
}

export interface ApiSessionBundle {
  accessToken: string;
  accessTokenExpiresAt: string;
  refreshSessionId: string;
  refreshToken: string;
  refreshTokenExpiresAt: string;
}

export interface VerifiedAccessToken {
  refreshSessionId: string;
  userId: string;
}

function getJwtSecret(): Uint8Array {
  const secret = getEnv().AUTH_SECRET;
  if (!secret) {
    throw new Error("AUTH_SECRET is required.");
  }
  return new TextEncoder().encode(secret);
}

function secondsFromNow(seconds: number): Date {
  return new Date(Date.now() + seconds * 1000);
}

function createOpaqueToken(): string {
  return randomBytes(32).toString("base64url");
}

export function hashOpaqueToken(token: string): string {
  return createHash("sha256").update(token).digest("hex");
}

async function buildAccessToken(
  userId: string,
  refreshSessionId: string,
): Promise<{ expiresAt: Date; token: string }> {
  const expiresAt = secondsFromNow(ACCESS_TOKEN_LIFETIME_SECONDS);
  const token = await new SignJWT({ sid: refreshSessionId, typ: "access" })
    .setProtectedHeader({ alg: "HS256" })
    .setSubject(userId)
    .setAudience(ACCESS_TOKEN_AUDIENCE)
    .setIssuer(ACCESS_TOKEN_ISSUER)
    .setIssuedAt()
    .setExpirationTime(expiresAt)
    .sign(getJwtSecret());
  return { expiresAt, token };
}

async function insertRefreshSession(
  userId: string,
  context: SessionContext,
): Promise<{
  expiresAt: Date;
  refreshSessionId: string;
  refreshToken: string;
}> {
  const db = getDb();
  const refreshToken = createOpaqueToken();
  const refreshSessionId = randomUUID();
  const expiresAt = secondsFromNow(REFRESH_TOKEN_LIFETIME_SECONDS);

  await db.insert(refreshSessions).values({
    id: refreshSessionId,
    userId,
    deviceLinkId: context.deviceLinkId ?? null,
    tokenHash: hashOpaqueToken(refreshToken),
    userAgent: context.userAgent ?? null,
    ipAddress: context.ipAddress ?? null,
    expiresAt,
  });

  return { expiresAt, refreshSessionId, refreshToken };
}

export async function issueApiSession(
  userId: string,
  context: SessionContext = {},
): Promise<ApiSessionBundle> {
  const refresh = await insertRefreshSession(userId, context);
  const access = await buildAccessToken(userId, refresh.refreshSessionId);

  return {
    accessToken: access.token,
    accessTokenExpiresAt: access.expiresAt.toISOString(),
    refreshSessionId: refresh.refreshSessionId,
    refreshToken: refresh.refreshToken,
    refreshTokenExpiresAt: refresh.expiresAt.toISOString(),
  };
}

export async function verifyApiAccessToken(
  token: string,
): Promise<VerifiedAccessToken | null> {
  try {
    const verified = await jwtVerify(token, getJwtSecret(), {
      audience: ACCESS_TOKEN_AUDIENCE,
      issuer: ACCESS_TOKEN_ISSUER,
    });
    const userId = verified.payload.sub;
    const refreshSessionId =
      typeof verified.payload.sid === "string" ? verified.payload.sid : null;

    if (!userId || !refreshSessionId) {
      return null;
    }

    return { refreshSessionId, userId };
  } catch {
    return null;
  }
}

export async function revokeRefreshSessionById(
  refreshSessionId: string,
  reason: string,
): Promise<void> {
  const db = getDb();
  await db
    .update(refreshSessions)
    .set({
      revokedAt: new Date(),
      revokedReason: reason,
      status: "revoked",
      updatedAt: new Date(),
    })
    .where(eq(refreshSessions.id, refreshSessionId));
}

export async function revokeAllRefreshSessionsForUser(userId: string): Promise<void> {
  const db = getDb();
  await db
    .update(refreshSessions)
    .set({
      revokedAt: new Date(),
      revokedReason: "user_requested",
      status: "revoked",
      updatedAt: new Date(),
    })
    .where(and(eq(refreshSessions.userId, userId), isNull(refreshSessions.revokedAt)));
}

export async function rotateRefreshToken(
  refreshToken: string,
  context: SessionContext = {},
): Promise<ApiSessionBundle | null> {
  const db = getDb();
  const tokenHash = hashOpaqueToken(refreshToken);

  const [session] = await db
    .select()
    .from(refreshSessions)
    .where(
      and(
        eq(refreshSessions.tokenHash, tokenHash),
        isNull(refreshSessions.revokedAt),
        gt(refreshSessions.expiresAt, new Date()),
      ),
    )
    .limit(1);

  if (!session) {
    return null;
  }

  await db
    .update(refreshSessions)
    .set({
      lastUsedAt: new Date(),
      revokedAt: new Date(),
      revokedReason: "rotated",
      status: "rotated",
      updatedAt: new Date(),
    })
    .where(eq(refreshSessions.id, session.id));

  return issueApiSession(session.userId, {
    deviceLinkId: session.deviceLinkId,
    ipAddress: context.ipAddress ?? session.ipAddress,
    userAgent: context.userAgent ?? session.userAgent,
  });
}

