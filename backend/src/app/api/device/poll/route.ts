import { z } from "zod";

import { pollDeviceLink } from "@/lib/auth/device-link";
import { jsonError } from "@/lib/http";

const pollSchema = z.object({
  device_code: z.string().min(1),
});

function requestContext(request: Request) {
  return {
    ipAddress: request.headers.get("x-forwarded-for"),
    userAgent: request.headers.get("user-agent"),
  };
}

export async function POST(request: Request): Promise<Response> {
  const parsed = pollSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return jsonError("invalid_request", "Invalid device poll request.", 400);
  }

  const result = await pollDeviceLink(parsed.data.device_code, requestContext(request));

  if (result.state === "error") {
    return jsonError(result.code, result.message, 400);
  }

  if (result.state === "pending") {
    return Response.json({
      expires_at: result.expiresAt,
      poll_interval_sec: result.pollIntervalSec,
      state: "pending",
    });
  }

  return Response.json({
    access_token: result.accessToken,
    access_token_expires_at: result.accessTokenExpiresAt,
    refresh_token: result.refreshToken,
    refresh_token_expires_at: result.refreshTokenExpiresAt,
    state: "approved",
  });
}

