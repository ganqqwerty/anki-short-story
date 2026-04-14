import type { ManagedModelDefinition } from "@/lib/managed/model-catalog";

export interface UsageSnapshot {
  inputTokens: number;
  outputTokens: number;
  totalTokens: number;
}

export interface CreditBalance {
  monthlyCreditsRemaining: number;
  rolloverCreditsRemaining: number;
  totalCreditsRemaining: number;
}

function roundCredits(value: number): number {
  return Math.ceil(value * 100) / 100;
}

export function calculateCreditCharge(
  usage: UsageSnapshot,
  model: ManagedModelDefinition,
): number {
  const inputCharge =
    (usage.inputTokens / 1000) * model.inputCreditRatePer1kTokens;
  const outputCharge =
    (usage.outputTokens / 1000) * model.outputCreditRatePer1kTokens;
  return roundCredits(inputCharge + outputCharge);
}

export function estimateMaximumCreditCharge(
  estimatedInputTokens: number,
  maxCompletionTokens: number,
  model: ManagedModelDefinition,
): number {
  return calculateCreditCharge(
    {
      inputTokens: estimatedInputTokens,
      outputTokens: maxCompletionTokens,
      totalTokens: estimatedInputTokens + maxCompletionTokens,
    },
    model,
  );
}

export function applyCreditCharge(
  balance: CreditBalance,
  creditsCharged: number,
): CreditBalance {
  const monthlyBurn = Math.min(balance.monthlyCreditsRemaining, creditsCharged);
  const rolloverBurn = Math.min(
    balance.rolloverCreditsRemaining,
    Math.max(0, creditsCharged - monthlyBurn),
  );

  const monthlyCreditsRemaining = roundCredits(
    balance.monthlyCreditsRemaining - monthlyBurn,
  );
  const rolloverCreditsRemaining = roundCredits(
    balance.rolloverCreditsRemaining - rolloverBurn,
  );

  return {
    monthlyCreditsRemaining,
    rolloverCreditsRemaining,
    totalCreditsRemaining: roundCredits(
      monthlyCreditsRemaining + rolloverCreditsRemaining,
    ),
  };
}

