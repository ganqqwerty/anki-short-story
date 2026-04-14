import { startDeviceLink } from "@/lib/auth/device-link";

export async function POST(): Promise<Response> {
  const deviceLink = await startDeviceLink();
  return Response.json({
    device_code: deviceLink.deviceCode,
    expires_at: deviceLink.expiresAt,
    poll_interval_sec: deviceLink.pollIntervalSec,
    user_code: deviceLink.userCode,
    verification_url: deviceLink.verificationUrl,
  });
}

