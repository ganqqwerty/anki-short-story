import { requireApiUserId } from "@/lib/auth/request-auth";
import { jsonError } from "@/lib/http";
import { toManagedApiError } from "@/lib/managed/errors";
import { listManagedModels } from "@/lib/managed/model-catalog";
import { getManagedAccountStatus } from "@/lib/schematic/account-status";

export async function GET(request: Request): Promise<Response> {
  try {
    const userId = await requireApiUserId(request);
    const status = await getManagedAccountStatus(userId);
    const models = listManagedModels();

    return Response.json({
      account: {
        buy_credits_url: status.buyCreditsUrl,
        has_managed_access: status.hasManagedAccess,
        monthly_credits_remaining: status.monthlyCreditsRemaining,
        plan_name: status.planName,
        portal_url: status.portalUrl,
        rollover_credits_remaining: status.rolloverCreditsRemaining,
        subscription_status: status.subscriptionStatus,
        total_credits_remaining: status.totalCreditsRemaining,
      },
      models: models.map((model) => ({
        label: model.label,
        max_completion_tokens: model.maxCompletionTokens,
        max_prompt_tokens: model.maxPromptTokens,
        model_key: model.modelKey,
        provider: model.provider,
        supports_structured_output: model.supportsStructuredOutput,
      })),
    });
  } catch (error) {
    const managedError = toManagedApiError(error);
    return jsonError(managedError.code, managedError.message, managedError.status);
  }
}
