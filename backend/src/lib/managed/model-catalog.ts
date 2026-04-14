import "server-only";

import { getEnv } from "@/env";

export type ManagedProvider = "gemini" | "openai";

export interface ManagedModelDefinition {
  active: boolean;
  inputCreditRatePer1kTokens: number;
  label: string;
  maxCompletionTokens: number;
  maxPromptTokens: number;
  modelKey: string;
  outputCreditRatePer1kTokens: number;
  provider: ManagedProvider;
  supportsStructuredOutput: boolean;
  upstreamModelId: string;
}

const CATALOG: ManagedModelDefinition[] = [
  {
    active: true,
    inputCreditRatePer1kTokens: 1,
    label: "OpenAI GPT-4o mini",
    maxCompletionTokens: 16_000,
    maxPromptTokens: 120_000,
    modelKey: "openai/gpt-4o-mini",
    outputCreditRatePer1kTokens: 4,
    provider: "openai",
    supportsStructuredOutput: true,
    upstreamModelId: "gpt-4o-mini",
  },
  {
    active: true,
    inputCreditRatePer1kTokens: 2,
    label: "OpenAI GPT-4.1 mini",
    maxCompletionTokens: 16_000,
    maxPromptTokens: 120_000,
    modelKey: "openai/gpt-4.1-mini",
    outputCreditRatePer1kTokens: 8,
    provider: "openai",
    supportsStructuredOutput: true,
    upstreamModelId: "gpt-4.1-mini",
  },
  {
    active: true,
    inputCreditRatePer1kTokens: 1,
    label: "Gemini 2.5 Flash",
    maxCompletionTokens: 16_000,
    maxPromptTokens: 120_000,
    modelKey: "gemini/gemini-2.5-flash",
    outputCreditRatePer1kTokens: 3,
    provider: "gemini",
    supportsStructuredOutput: true,
    upstreamModelId: "gemini-2.5-flash",
  },
  {
    active: true,
    inputCreditRatePer1kTokens: 4,
    label: "Gemini 2.5 Pro",
    maxCompletionTokens: 16_000,
    maxPromptTokens: 120_000,
    modelKey: "gemini/gemini-2.5-pro",
    outputCreditRatePer1kTokens: 12,
    provider: "gemini",
    supportsStructuredOutput: true,
    upstreamModelId: "gemini-2.5-pro",
  },
];

function providerConfigured(provider: ManagedProvider): boolean {
  const env = getEnv();
  return provider === "openai"
    ? Boolean(env.OPENAI_API_KEY)
    : Boolean(env.GEMINI_API_KEY);
}

export function listManagedModels(): ManagedModelDefinition[] {
  return CATALOG.filter((model) => model.active && providerConfigured(model.provider));
}

export function getManagedModel(modelKey: string): ManagedModelDefinition | null {
  return listManagedModels().find((model) => model.modelKey === modelKey) ?? null;
}

export function clampMaxCompletionTokens(
  requested: number,
  model: ManagedModelDefinition,
): number {
  return Math.max(1, Math.min(requested, model.maxCompletionTokens));
}

