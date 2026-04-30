import "server-only";

import { auth } from "@/auth";
import { verifyApiAccessToken } from "@/lib/auth/api-tokens";
import { ManagedApiError } from "@/lib/managed/errors";

function extractBearerToken(request: Request): string | null {
  const header = request.headers.get("authorization");
  if (!header?.startsWith("Bearer ")) {
    return null;
  }
  return header.slice("Bearer ".length).trim();
}

export async function requireApiUserId(request: Request): Promise<string> {
  const token = extractBearerToken(request);
  if (!token) {
    throw new ManagedApiError("unauthenticated", "Missing bearer token.", 401, false);
  }

  const verified = await verifyApiAccessToken(token);
  if (!verified) {
    throw new ManagedApiError(
      "unauthenticated",
      "Invalid or expired access token.",
      401,
      false,
    );
  }

  return verified.userId;
}

export async function requireWebUserId(): Promise<string> {
  const session = await auth();
  const userId = session?.user?.id;
  if (!userId) {
    throw new Error("You must be signed in.");
  }
  return userId;
}

