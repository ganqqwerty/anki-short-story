"use server";

import { redirect } from "next/navigation";

import { auth, signOut } from "@/auth";
import { revokeAllRefreshSessionsForUser } from "@/lib/auth/api-tokens";

export async function revokeApiSessionsAction(): Promise<void> {
  const session = await auth();
  const userId = session?.user?.id;
  if (!userId) {
    redirect("/login");
  }

  await revokeAllRefreshSessionsForUser(userId);
  redirect("/account?revoked=1");
}

export async function signOutAction(): Promise<void> {
  await signOut({ redirectTo: "/login" });
}

