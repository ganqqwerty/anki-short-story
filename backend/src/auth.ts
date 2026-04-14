import NextAuth from "next-auth";
import Google from "next-auth/providers/google";
import Nodemailer from "next-auth/providers/nodemailer";

import { DrizzleAdapter } from "@auth/drizzle-adapter";

import { getEnv } from "@/env";
import { getDb } from "@/lib/db/client";
import { authAccounts, users, verificationTokens } from "@/lib/db/schema";
import { ensureSchematicCustomer } from "@/lib/schematic/customer";

const env = getEnv();
const providers = [];

if (env.AUTH_GOOGLE_ID && env.AUTH_GOOGLE_SECRET) {
  providers.push(
    Google({
      clientId: env.AUTH_GOOGLE_ID,
      clientSecret: env.AUTH_GOOGLE_SECRET,
    }),
  );
}

if (
  env.AUTH_SMTP_HOST &&
  env.AUTH_SMTP_USER &&
  env.AUTH_SMTP_PASSWORD &&
  env.AUTH_EMAIL_FROM
) {
  providers.push(
    Nodemailer({
      from: env.AUTH_EMAIL_FROM,
      server: {
        host: env.AUTH_SMTP_HOST,
        port: env.AUTH_SMTP_PORT,
        auth: {
          user: env.AUTH_SMTP_USER,
          pass: env.AUTH_SMTP_PASSWORD,
        },
      },
    }),
  );
}

export const { auth, handlers, signIn, signOut } = NextAuth({
  adapter: DrizzleAdapter(getDb(), {
    accountsTable: authAccounts,
    usersTable: users,
    verificationTokensTable: verificationTokens,
  }),
  callbacks: {
    async session({ session, token }) {
      if (session.user && token.sub) {
        session.user.id = token.sub;
      }
      return session;
    },
  },
  events: {
    async signIn({ user }) {
      if (user.id) {
        await ensureSchematicCustomer(user.id);
      }
    },
  },
  pages: {
    signIn: "/login",
  },
  providers,
  session: {
    strategy: "jwt",
  },
  trustHost: env.AUTH_TRUST_HOST !== "false",
});

