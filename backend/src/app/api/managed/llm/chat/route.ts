import { z } from "zod";

import { requireApiUserId } from "@/lib/auth/request-auth";
import { jsonError } from "@/lib/http";
import { executeManagedChat } from "@/lib/managed/chat";
import { toManagedApiError } from "@/lib/managed/errors";
import { getManagedAccountStatus } from "@/lib/schematic/account-status";

const requestSchema = z.object({
  max_completion_tokens: z.number().int().positive(),
  messages: z.array(
    z.object({
      content: z.string().min(1),
      role: z.enum(["assistant", "system", "user"]),
    }),
  ),
  metadata: z.record(z.string(), z.unknown()).optional(),
  model_key: z.string().min(1),
  request_id: z.string().min(1),
  structured_output: z
    .object({
      name: z.string().optional(),
      schema: z.record(z.string(), z.unknown()),
    })
    .optional(),
});

export async function POST(request: Request): Promise<Response> {
  let userId = "";

  try {
    userId = await requireApiUserId(request);
    const parsed = requestSchema.safeParse(await request.json().catch(() => null));
    if (!parsed.success) {
      return jsonError("invalid_request", "Invalid managed chat payload.", 400);
    }

    const result = await executeManagedChat(userId, {
      maxCompletionTokens: parsed.data.max_completion_tokens,
      messages: parsed.data.messages,
      metadata: parsed.data.metadata,
      modelKey: parsed.data.model_key,
      requestId: parsed.data.request_id,
      structuredOutput: parsed.data.structured_output,
    });

    return Response.json({
      content: result.content,
      credits_charged: result.creditsCharged,
      monthly_credits_remaining: result.monthlyCreditsRemaining,
      rollover_credits_remaining: result.rolloverCreditsRemaining,
      structured_content: result.structuredContent,
      usage: {
        input_tokens: result.usage.inputTokens,
        output_tokens: result.usage.outputTokens,
        total_tokens: result.usage.totalTokens,
      },
    });
  } catch (error) {
    const managedError = toManagedApiError(error);
    const status = userId ? await getManagedAccountStatus(userId) : null;

    return jsonError(managedError.code, managedError.message, managedError.status, {
      account_url: status?.portalUrl,
      buy_credits_url: status?.buyCreditsUrl,
      retryable: managedError.retryable,
    });
  }
}

