import { z } from "zod";

const envSchema = z.object({
  NODE_ENV: z.enum(["development", "test", "production"]).default("development"),
  DATABASE_URL: z.string().optional().default(""),
  AUTH_SECRET: z.string().optional().default(""),
  AUTH_URL: z.string().optional().default("http://localhost:3000"),
  AUTH_TRUST_HOST: z.string().optional().default("true"),
  AUTH_GOOGLE_ID: z.string().optional().default(""),
  AUTH_GOOGLE_SECRET: z.string().optional().default(""),
  AUTH_SMTP_HOST: z.string().optional().default(""),
  AUTH_SMTP_PORT: z.coerce.number().optional().default(587),
  AUTH_SMTP_USER: z.string().optional().default(""),
  AUTH_SMTP_PASSWORD: z.string().optional().default(""),
  AUTH_EMAIL_FROM: z.string().optional().default("Anki Short Story <noreply@example.com>"),
  OPENAI_API_KEY: z.string().optional().default(""),
  GEMINI_API_KEY: z.string().optional().default(""),
  SCHEMATIC_SECRET_KEY: z.string().optional().default(""),
  SCHEMATIC_BASE_PATH: z.string().optional().default("https://api.schematichq.com"),
  SCHEMATIC_COMPANY_KEY_NAME: z.string().optional().default("app_user_id"),
  SCHEMATIC_CUSTOMER_PORTAL_COMPONENT_ID: z.string().optional().default(""),
  SCHEMATIC_CREDIT_CHECKOUT_COMPONENT_ID: z.string().optional().default(""),
  SCHEMATIC_CREDIT_EVENT_NAME: z.string().optional().default("managed_llm_credits_used"),
  NEXT_PUBLIC_SCHEMATIC_PUBLISHABLE_KEY: z.string().optional().default(""),
});

export type AppEnv = z.infer<typeof envSchema>;

let cachedEnv: AppEnv | undefined;

export function getEnv(): AppEnv {
  if (!cachedEnv) {
    cachedEnv = envSchema.parse(process.env);
  }
  return cachedEnv;
}

export function isProduction(): boolean {
  return getEnv().NODE_ENV === "production";
}

export function resetEnvCacheForTests(): void {
  cachedEnv = undefined;
}
