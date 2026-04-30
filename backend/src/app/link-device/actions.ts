"use server";

import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { approveDeviceLinkForUser } from "@/lib/auth/device-link";

export async function approveDeviceAction(formData: FormData): Promise<void> {
  const session = await auth();
  const userId = session?.user?.id;
  if (!userId) {
    redirect("/login?redirectTo=/link-device");
  }

  const userCode = formData.get("user_code");
  const result = await approveDeviceLinkForUser(
    userId,
    typeof userCode === "string" ? userCode : "",
  );

  const params = new URLSearchParams();
  params.set("ok", result.ok ? "1" : "0");
  params.set("message", result.message);
  redirect(`/link-device?${params.toString()}`);
}

