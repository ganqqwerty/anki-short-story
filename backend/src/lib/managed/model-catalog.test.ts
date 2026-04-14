import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { resetEnvCacheForTests } from "@/env";

const ORIGINAL_ENV = { ...process.env };

describe("model catalog", () => {
  beforeEach(() => {
    vi.resetModules();
    process.env = { ...ORIGINAL_ENV };
    resetEnvCacheForTests();
  });

  afterEach(() => {
    process.env = { ...ORIGINAL_ENV };
    resetEnvCacheForTests();
  });

  it("hides providers that are not configured", async () => {
    process.env.OPENAI_API_KEY = "openai-test";
    process.env.GEMINI_API_KEY = "";
    resetEnvCacheForTests();

    const { listManagedModels } = await import("@/lib/managed/model-catalog");
    expect(listManagedModels().every((model) => model.provider === "openai")).toBe(true);
  });

  it("returns a model by key when that provider is configured", async () => {
    process.env.OPENAI_API_KEY = "openai-test";
    process.env.GEMINI_API_KEY = "gemini-test";
    resetEnvCacheForTests();

    const { getManagedModel } = await import("@/lib/managed/model-catalog");
    expect(getManagedModel("gemini/gemini-2.5-flash")?.provider).toBe("gemini");
  });
});

