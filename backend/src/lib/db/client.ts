import "server-only";

import { drizzle } from "drizzle-orm/postgres-js";
import postgres from "postgres";

import { getEnv } from "@/env";
import * as schema from "@/lib/db/schema";

type DbInstance = ReturnType<typeof drizzle<typeof schema>>;

let sqlClient: ReturnType<typeof postgres> | undefined;
let dbClient: DbInstance | undefined;

export function getDb(): DbInstance {
  if (dbClient) {
    return dbClient;
  }

  const connectionString = getEnv().DATABASE_URL;
  if (!connectionString) {
    throw new Error("DATABASE_URL is required.");
  }

  sqlClient = postgres(connectionString, {
    prepare: false,
  });
  dbClient = drizzle(sqlClient, { schema });
  return dbClient;
}

export async function closeDb(): Promise<void> {
  if (sqlClient) {
    await sqlClient.end();
    sqlClient = undefined;
    dbClient = undefined;
  }
}

