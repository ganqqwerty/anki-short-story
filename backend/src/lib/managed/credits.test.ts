import { describe, expect, it } from "vitest";

import {
  applyCreditCharge,
  calculateCreditCharge,
  estimateMaximumCreditCharge,
} from "@/lib/managed/credits";
import type { ManagedModelDefinition } from "@/lib/managed/model-catalog";

const MODEL: ManagedModelDefinition = {
  active: true,
  inputCreditRatePer1kTokens: 1,
  label: "Test model",
  maxCompletionTokens: 4000,
  maxPromptTokens: 8000,
  modelKey: "openai/test-model",
  outputCreditRatePer1kTokens: 4,
  provider: "openai",
  supportsStructuredOutput: true,
  upstreamModelId: "test-model",
};

describe("credits", () => {
  it("calculates charges from input and output tokens", () => {
    expect(
      calculateCreditCharge(
        {
          inputTokens: 1500,
          outputTokens: 500,
          totalTokens: 2000,
        },
        MODEL,
      ),
    ).toBe(3.5);
  });

  it("estimates a maximum charge using the completion cap", () => {
    expect(estimateMaximumCreditCharge(2000, 1000, MODEL)).toBe(6);
  });

  it("burns monthly credits before rollover top-ups", () => {
    expect(
      applyCreditCharge(
        {
          monthlyCreditsRemaining: 5,
          rolloverCreditsRemaining: 3,
          totalCreditsRemaining: 8,
        },
        6.5,
      ),
    ).toEqual({
      monthlyCreditsRemaining: 0,
      rolloverCreditsRemaining: 1.5,
      totalCreditsRemaining: 1.5,
    });
  });
});

