import "server-only";

import { SchematicClient } from "@schematichq/schematic-typescript-node";

import { getEnv } from "@/env";

let cachedClient: SchematicClient | null | undefined;

export function getSchematicClient(): SchematicClient {
  if (cachedClient === undefined) {
    const env = getEnv();
    cachedClient = env.SCHEMATIC_SECRET_KEY
      ? new SchematicClient({
          apiKey: env.SCHEMATIC_SECRET_KEY,
          basePath: env.SCHEMATIC_BASE_PATH,
        })
      : null;
  }

  if (!cachedClient) {
    throw new Error("SCHEMATIC_SECRET_KEY is required.");
  }

  return cachedClient;
}

export function hasSchematicConfiguration(): boolean {
  return Boolean(getEnv().SCHEMATIC_SECRET_KEY);
}

