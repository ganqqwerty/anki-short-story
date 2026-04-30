"use server";

import { redirect } from "next/navigation";

import { signIn } from "@/auth";
import { getEnv } from "@/env";

function getRedirectTo(formData: FormData): string {
  const redirectTo = formData.get("redirectTo");
  return typeof redirectTo === "string" && redirectTo.startsWith("/")
    ? redirectTo
    : "/account";
}

export async function signInWithGoogle(formData: FormData): Promise<void> {
  const env = getEnv();
  if (!env.AUTH_GOOGLE_ID || !env.AUTH_GOOGLE_SECRET) {
    throw new Error("Google sign-in is not configured.");
  }

  await signIn("google", { redirectTo: getRedirectTo(formData) });
}

export async function signInWithEmail(formData: FormData): Promise<void> {
  const env = getEnv();
  if (!env.AUTH_SMTP_HOST || !env.AUTH_SMTP_USER || !env.AUTH_SMTP_PASSWORD) {
    throw new Error("Email sign-in is not configured.");
  }

  const email = formData.get("email");
  if (typeof email !== "string" || email.length === 0) {
    throw new Error("Email is required.");
  }

  await signIn("nodemailer", {
    email,
    redirectTo: getRedirectTo(formData),
  });
  redirect("/login?sent=1");
}

