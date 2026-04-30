import "server-only";

import { and, eq, isNull } from "drizzle-orm";

import { ManagedApiError } from "@/lib/managed/errors";
import {
  applyCreditCharge,
  calculateCreditCharge,
  estimateMaximumCreditCharge,
  type CreditBalance,
} from "@/lib/managed/credits";
import { getDb } from "@/lib/db/client";
import { llmRequests } from "@/lib/db/schema";
import {
  clampMaxCompletionTokens,
  getManagedModel,
} from "@/lib/managed/model-catalog";
import { callGeminiProvider } from "@/lib/managed/providers/gemini";
import { callOpenAIProvider } from "@/lib/managed/providers/openai";
import { estimateMessageTokens, type ChatMessage } from "@/lib/managed/token-estimate";
import { getManagedAccountStatus } from "@/lib/schematic/account-status";
import { meterManagedCreditUsage } from "@/lib/schematic/usage-metering";

export interface ManagedChatRequest {
  maxCompletionTokens: number;
  messages: ChatMessage[];
  metadata?: Record<string, unknown>;
  modelKey: string;
  requestId: string;
  structuredOutput?: {
    name?: string;
    schema: Record<string, unknown>;
  };
}

export interface ManagedChatResult {
  content: string;
  creditsCharged: number;
  monthlyCreditsRemaining: number;
  rolloverCreditsRemaining: number;
  structuredContent?: unknown;
  usage: {
    inputTokens: number;
    outputTokens: number;
    totalTokens: number;
  };
}

function accountBalanceFromStatus(status: Awaited<ReturnType<typeof getManagedAccountStatus>>): CreditBalance {
  return {
    monthlyCreditsRemaining: status.monthlyCreditsRemaining,
    rolloverCreditsRemaining: status.rolloverCreditsRemaining,
    totalCreditsRemaining: status.totalCreditsRemaining,
  };
}

async function callProvider(input: ManagedChatRequest, userId: string) {
  const model = getManagedModel(input.modelKey);
  if (!model) {
    throw new ManagedApiError(
      "invalid_request",
      "Unknown managed model key.",
      400,
      false,
    );
  }

  if (input.structuredOutput && !model.supportsStructuredOutput) {
    throw new ManagedApiError(
      "invalid_request",
      "That managed model does not support structured output.",
      400,
      false,
    );
  }

  const db = getDb();
  const [existing] = await db
    .select()
    .from(llmRequests)
    .where(
      and(eq(llmRequests.userId, userId), eq(llmRequests.requestId, input.requestId)),
    )
    .limit(1);

  if (existing?.status === "succeeded") {
    return {
      content: existing.responseContent ?? "",
      creditsCharged: Number(existing.creditsCharged ?? "0"),
      monthlyCreditsRemaining: 0,
      rolloverCreditsRemaining: 0,
      structuredContent: existing.structuredContent ?? undefined,
      usage: {
        inputTokens: existing.inputTokens ?? 0,
        outputTokens: existing.outputTokens ?? 0,
        totalTokens: existing.totalTokens ?? 0,
      },
    } satisfies ManagedChatResult;
  }

  if (existing?.status === "failed") {
    throw new ManagedApiError(
      (existing.errorCode as "invalid_request" | "provider_error" | "rate_limited") ??
        "provider_error",
      existing.errorMessage ?? "This request already failed.",
      400,
      false,
    );
  }

  if (existing?.status === "processing") {
    throw new ManagedApiError(
      "request_in_progress",
      "This request is already in progress.",
      409,
      true,
    );
  }

  const [activeRequest] = await db
    .select({ id: llmRequests.id })
    .from(llmRequests)
    .where(
      and(eq(llmRequests.userId, userId), eq(llmRequests.status, "processing")),
    )
    .limit(1);

  if (activeRequest) {
    throw new ManagedApiError(
      "request_in_progress",
      "Only one managed generation request is allowed at a time.",
      409,
      true,
    );
  }

  const accountStatus = await getManagedAccountStatus(userId);
  if (!accountStatus.hasManagedAccess) {
    throw new ManagedApiError(
      "forbidden_plan",
      "Managed generation is not available for this account.",
      403,
      false,
    );
  }

  const estimatedMaxCharge = estimateMaximumCreditCharge(
    estimateMessageTokens(input.messages),
    clampMaxCompletionTokens(input.maxCompletionTokens, model),
    model,
  );

  if (accountStatus.totalCreditsRemaining < estimatedMaxCharge) {
    throw new ManagedApiError(
      "insufficient_credits",
      "You do not have enough managed credits for this request.",
      402,
      false,
    );
  }

  await db.insert(llmRequests).values({
    id: crypto.randomUUID(),
    userId,
    requestId: input.requestId,
    modelKey: model.modelKey,
    provider: model.provider,
    upstreamModel: model.upstreamModelId,
    status: "processing",
    metadata: input.metadata,
  });

  try {
    const providerResult =
      model.provider === "openai"
        ? await callOpenAIProvider({
            maxCompletionTokens: clampMaxCompletionTokens(
              input.maxCompletionTokens,
              model,
            ),
            messages: input.messages,
            model,
            structuredOutput: input.structuredOutput,
          })
        : await callGeminiProvider({
            maxCompletionTokens: clampMaxCompletionTokens(
              input.maxCompletionTokens,
              model,
            ),
            messages: input.messages,
            model,
            structuredOutput: input.structuredOutput,
          });

    const creditsCharged = calculateCreditCharge(providerResult.usage, model);
    const remaining = applyCreditCharge(
      accountBalanceFromStatus(accountStatus),
      creditsCharged,
    );

    await db
      .update(llmRequests)
      .set({
        creditsCharged: creditsCharged.toFixed(2),
        errorCode: null,
        errorMessage: null,
        finishedAt: new Date(),
        inputTokens: providerResult.usage.inputTokens,
        outputTokens: providerResult.usage.outputTokens,
        responseContent: providerResult.content,
        status: "succeeded",
        structuredContent: providerResult.structuredContent,
        totalTokens: providerResult.usage.totalTokens,
        updatedAt: new Date(),
      })
      .where(
        and(eq(llmRequests.userId, userId), eq(llmRequests.requestId, input.requestId)),
      );

    await meterManagedCreditUsage({
      creditsCharged,
      modelKey: model.modelKey,
      provider: model.provider,
      requestId: input.requestId,
      usage: providerResult.usage,
      userId,
    });

    return {
      content: providerResult.content,
      creditsCharged,
      monthlyCreditsRemaining: remaining.monthlyCreditsRemaining,
      rolloverCreditsRemaining: remaining.rolloverCreditsRemaining,
      structuredContent: providerResult.structuredContent,
      usage: providerResult.usage,
    } satisfies ManagedChatResult;
  } catch (error) {
    const message = error instanceof Error ? error.message : "Managed request failed.";
    const code =
      error instanceof ManagedApiError ? error.code : "provider_error";

    await db
      .update(llmRequests)
      .set({
        errorCode: code,
        errorMessage: message,
        finishedAt: new Date(),
        status: "failed",
        updatedAt: new Date(),
      })
      .where(
        and(
          eq(llmRequests.userId, userId),
          eq(llmRequests.requestId, input.requestId),
          isNull(llmRequests.finishedAt),
        ),
      );

    throw error;
  }
}

export async function executeManagedChat(
  userId: string,
  request: ManagedChatRequest,
): Promise<ManagedChatResult> {
  return callProvider(request, userId);
}
