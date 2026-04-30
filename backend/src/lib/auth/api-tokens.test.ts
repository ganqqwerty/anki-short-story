import { SignJWT } from "jose";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { resetEnvCacheForTests } from "@/env";
import { hashOpaqueToken, verifyApiAccessToken } from "@/lib/auth/api-tokens";

const ORIGINAL_ENV = { ...process.env };

describe("api tokens", () => {
  beforeEach(() => {
    process.env = { ...ORIGINAL_ENV, AUTH_SECRET: "test-secret" };
    resetEnvCacheForTests();
  });

  afterEach(() => {
    process.env = { ...ORIGINAL_ENV };
    resetEnvCacheForTests();
  });

  it("hashes opaque tokens deterministically", () => {
    expect(hashOpaqueToken("abc")).toBe(hashOpaqueToken("abc"));
  });

  it("verifies signed access tokens", async () => {
    const token = await new SignJWT({ sid: "session-1", typ: "access" })
      .setProtectedHeader({ alg: "HS256" })
      .setSubject("user-1")
      .setAudience("anki-short-story-managed-api")
      .setIssuer("anki-short-story-backend")
      .setIssuedAt()
      .setExpirationTime("15m")
      .sign(new TextEncoder().encode("test-secret"));

    await expect(verifyApiAccessToken(token)).resolves.toEqual({
      refreshSessionId: "session-1",
      userId: "user-1",
    });
  });
});

