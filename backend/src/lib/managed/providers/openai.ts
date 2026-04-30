import "server-only";

import { getEnv } from "@/env";
import {
  ManagedProviderError,
} from "@/lib/managed/errors";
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

function completionLimitField(model: string): "max_completion_tokens" | "max_tokens" {
  return model.toLowerCase().startsWith("gpt-5")
    ? "max_completion_tokens"
    : "max_tokens";
}

function extractOpenAIText(message: unknown): string | null {
  if (!message || typeof message !== "object") {
    return null;
  }

  const content = (message as { content?: unknown }).content;
  if (typeof content === "string") {
    return content;
  }

  if (Array.isArray(content)) {
    const text = content
      .map((part) => {
        if (typeof part === "string") {
          return part;
        }
        if (
          part &&
          typeof part === "object" &&
          "text" in part &&
          typeof (part as { text?: unknown }).text === "string"
        ) {
          return (part as { text: string }).text;
        }
        return "";
      })
      .join("");
    return text || null;
  }

  return null;
}

function maybeParseStructuredContent(
  content: string,
  structuredOutput?: StructuredOutputConfig,
): unknown {
  if (!structuredOutput) {
    return undefined;
  }

  try {
    return JSON.parse(content);
  } catch {
    return undefined;
  }
}

export async function callOpenAIProvider(input: {
  maxCompletionTokens: number;
  messages: ChatMessage[];
  model: ManagedModelDefinition;
  structuredOutput?: StructuredOutputConfig;
}): Promise<ProviderCallResult> {
  const env = getEnv();
  if (!env.OPENAI_API_KEY) {
    throw new ManagedProviderError(
      "provider_error",
      "OpenAI is not configured on the backend.",
    );
  }

  const body: Record<string, unknown> = {
    messages: input.messages,
    model: input.model.upstreamModelId,
  };

  body[completionLimitField(input.model.upstreamModelId)] = input.maxCompletionTokens;

  if (input.structuredOutput) {
    body.response_format = {
      type: "json_schema",
      json_schema: {
        name: input.structuredOutput.name ?? "managed_response",
        schema: input.structuredOutput.schema,
        strict: true,
      },
    };
  }

  let response: Response;
  try {
    response = await fetch("https://api.openai.com/v1/chat/completions", {
      body: JSON.stringify(body),
      headers: {
        Authorization: `Bearer ${env.OPENAI_API_KEY}`,
        "Content-Type": "application/json",
      },
      method: "POST",
    });
  } catch (error) {
    throw new ManagedProviderError(
      "network_error",
      error instanceof Error ? error.message : "OpenAI network error.",
      true,
    );
  }

  const payload = (await response.json().catch(() => ({}))) as Record<string, unknown>;
  if (!response.ok) {
    const message =
      (payload.error as { message?: string } | undefined)?.message ??
      "OpenAI request failed.";
    if (response.status === 429) {
      throw new ManagedProviderError("rate_limited", message, true);
    }
    if (response.status >= 400 && response.status < 500) {
      throw new ManagedProviderError("invalid_request", message, false);
    }
    throw new ManagedProviderError("provider_error", message, true);
  }

  const choices = Array.isArray(payload.choices) ? payload.choices : [];
  const firstChoice =
    choices.length > 0 && typeof choices[0] === "object" ? choices[0] : null;
  const message =
    firstChoice && "message" in firstChoice
      ? (firstChoice as { message?: unknown }).message
      : null;
  const content = extractOpenAIText(message);

  if (!content) {
    throw new ManagedProviderError(
      "provider_error",
      "OpenAI returned no usable text.",
    );
  }

  const usageObject =
    payload.usage && typeof payload.usage === "object"
      ? (payload.usage as {
          completion_tokens?: number;
          prompt_tokens?: number;
          total_tokens?: number;
        })
      : {};

  const inputTokens = usageObject.prompt_tokens ?? estimateMessageTokens(input.messages);
  const outputTokens = usageObject.completion_tokens ?? estimateTextTokens(content);

  return {
    content,
    structuredContent: maybeParseStructuredContent(content, input.structuredOutput),
    usage: {
      inputTokens,
      outputTokens,
      totalTokens: usageObject.total_tokens ?? inputTokens + outputTokens,
    },
  };
}

