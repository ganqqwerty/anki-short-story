import "server-only";

import { getEnv } from "@/env";
import { ManagedProviderError } from "@/lib/managed/errors";
import type { UsageSnapshot } from "@/lib/managed/credits";
import type { ManagedModelDefinition } from "@/lib/managed/model-catalog";
import {
  estimateMessageTokens,
  estimateTextTokens,
  type ChatMessage,
} from "@/lib/managed/token-estimate";

interface StructuredOutputConfig {
  name?: string;
  schema: Record<string, unknown>;
}

export interface ProviderCallResult {
  content: string;
  structuredContent?: unknown;
  usage: UsageSnapshot;
}

function buildGeminiBody(input: {
  maxCompletionTokens: number;
  messages: ChatMessage[];
  structuredOutput?: StructuredOutputConfig;
}) {
  const systemParts = input.messages
    .filter((message) => message.role === "system")
    .map((message) => message.content);
  const contents = input.messages
    .filter((message) => message.role !== "system")
    .map((message) => ({
      parts: [{ text: message.content }],
      role: message.role === "assistant" ? "model" : "user",
    }));

  return {
    contents,
    generationConfig: {
      maxOutputTokens: input.maxCompletionTokens,
      responseMimeType: input.structuredOutput ? "application/json" : undefined,
      responseJsonSchema: input.structuredOutput?.schema,
    },
    systemInstruction:
      systemParts.length > 0
        ? {
            parts: [{ text: systemParts.join("\n\n") }],
          }
        : undefined,
  };
}

function extractGeminiText(payload: Record<string, unknown>): string | null {
  const candidates = Array.isArray(payload.candidates) ? payload.candidates : [];
  const firstCandidate =
    candidates.length > 0 && typeof candidates[0] === "object" ? candidates[0] : null;
  const content =
    firstCandidate && "content" in firstCandidate
      ? (firstCandidate as { content?: unknown }).content
      : null;

  if (!content || typeof content !== "object") {
    return null;
  }

  const parts = Array.isArray((content as { parts?: unknown[] }).parts)
    ? (content as { parts: Array<{ text?: string; thought?: boolean }> }).parts
    : [];

  const text = parts.filter((part) => !part.thought).map((part) => part.text ?? "").join("");
  return text || null;
}

export async function callGeminiProvider(input: {
  maxCompletionTokens: number;
  messages: ChatMessage[];
  model: ManagedModelDefinition;
  structuredOutput?: StructuredOutputConfig;
}): Promise<ProviderCallResult> {
  const env = getEnv();
  if (!env.GEMINI_API_KEY) {
    throw new ManagedProviderError(
      "provider_error",
      "Gemini is not configured on the backend.",
    );
  }

  let response: Response;
  try {
    response = await fetch(
      `https://generativelanguage.googleapis.com/v1beta/models/${input.model.upstreamModelId}:generateContent`,
      {
        body: JSON.stringify(buildGeminiBody(input)),
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": env.GEMINI_API_KEY,
        },
        method: "POST",
      },
    );
  } catch (error) {
    throw new ManagedProviderError(
      "network_error",
      error instanceof Error ? error.message : "Gemini network error.",
      true,
    );
  }

  const payload = (await response.json().catch(() => ({}))) as Record<string, unknown>;
  if (!response.ok) {
    const message =
      (payload.error as { message?: string } | undefined)?.message ??
      "Gemini request failed.";
    if (response.status === 429) {
      throw new ManagedProviderError("rate_limited", message, true);
    }
    if (response.status >= 400 && response.status < 500) {
      throw new ManagedProviderError("invalid_request", message, false);
    }
    throw new ManagedProviderError("provider_error", message, true);
  }

  const content = extractGeminiText(payload);
  if (!content) {
    throw new ManagedProviderError(
      "provider_error",
      "Gemini returned no usable text.",
    );
  }

  const usageObject =
    payload.usageMetadata && typeof payload.usageMetadata === "object"
      ? (payload.usageMetadata as {
          candidatesTokenCount?: number;
          promptTokenCount?: number;
          totalTokenCount?: number;
        })
      : {};

  const inputTokens = usageObject.promptTokenCount ?? estimateMessageTokens(input.messages);
  const outputTokens = usageObject.candidatesTokenCount ?? estimateTextTokens(content);

  return {
    content,
    structuredContent: input.structuredOutput
      ? (() => {
          try {
            return JSON.parse(content);
          } catch {
            throw new ManagedProviderError(
              "provider_error",
              "Gemini returned invalid structured JSON.",
            );
          }
        })()
      : undefined,
    usage: {
      inputTokens,
      outputTokens,
      totalTokens: usageObject.totalTokenCount ?? inputTokens + outputTokens,
    },
  };
}
