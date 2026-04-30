import { z } from "zod";

import { rotateRefreshToken } from "@/lib/auth/api-tokens";
import { jsonError } from "@/lib/http";

const refreshSchema = z.object({
  refresh_token: z.string().min(1),
});

function requestContext(request: Request) {
  return {
    ipAddress: request.headers.get("x-forwarded-for"),
    userAgent: request.headers.get("user-agent"),
  };
}

export async function POST(request: Request): Promise<Response> {
  const parsed = refreshSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return jsonError("invalid_request", "Invalid refresh request.", 400);
  }

  const session = await rotateRefreshToken(
    parsed.data.refresh_token,
    requestContext(request),
  );

  if (!session) {
    return jsonError("unauthenticated", "Refresh token is invalid or expired.", 401);
  }

  return Response.json({
    access_token: session.accessToken,
    access_token_expires_at: session.accessTokenExpiresAt,
    refresh_token: session.refreshToken,
    refresh_token_expires_at: session.refreshTokenExpiresAt,
  });
}

