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
    vi.unstubAllGlobals();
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
    expect(getManagedModel("gemini/gemini-3.5-flash-lite")?.provider).toBe("gemini");
    expect(getManagedModel("openai/gpt-6-luna")?.provider).toBe("openai");
  });

  it("sends current structured request formats and skips thought parts", async () => {
    process.env.OPENAI_API_KEY = "openai-test";
    process.env.GEMINI_API_KEY = "gemini-test";
    resetEnvCacheForTests();
    const { listManagedModels } = await import("@/lib/managed/model-catalog");
    const { callOpenAIProvider } = await import("@/lib/managed/providers/openai");
    const { callGeminiProvider } = await import("@/lib/managed/providers/gemini");
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(Response.json({ choices: [{ message: { content: "{}" } }] }))
      .mockResolvedValueOnce(Response.json({ candidates: [{ content: {
        parts: [{ thought: true, text: "hidden" }, { text: "{}" }],
      } }] }));
    vi.stubGlobal("fetch", fetchMock);
    const options = {
      maxCompletionTokens: 100,
      messages: [{ role: "user" as const, content: "Hello" }],
      structuredOutput: { schema: { type: "object" } },
    };
    const models = listManagedModels();
    await callOpenAIProvider({ ...options, model: models.find(m => m.provider === "openai")! });
    const result = await callGeminiProvider({
      ...options, model: models.find(m => m.provider === "gemini")!,
    });
    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toMatchObject({
      max_completion_tokens: 100, response_format: { type: "json_schema" },
    });
    expect(fetchMock.mock.calls[1][0]).not.toContain("gemini-test");
    expect(fetchMock.mock.calls[1][1].headers["x-goog-api-key"]).toBe("gemini-test");
    expect(JSON.parse(fetchMock.mock.calls[1][1].body).generationConfig.responseJsonSchema)
      .toEqual(options.structuredOutput.schema);
    expect(result.structuredContent).toEqual({});
  });
});

