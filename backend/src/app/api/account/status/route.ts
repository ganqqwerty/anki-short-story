import { requireApiUserId } from "@/lib/auth/request-auth";
import { jsonError } from "@/lib/http";
import { toManagedApiError } from "@/lib/managed/errors";
import { getManagedAccountStatus } from "@/lib/schematic/account-status";

export async function GET(request: Request): Promise<Response> {
  try {
    const userId = await requireApiUserId(request);
    const status = await getManagedAccountStatus(userId);

    return Response.json({
      buy_credits_url: status.buyCreditsUrl,
      logged_in: true,
      monthly_credits_remaining: status.monthlyCreditsRemaining,
      plan_name: status.planName,
      portal_url: status.portalUrl,
      rollover_credits_remaining: status.rolloverCreditsRemaining,
      subscription_status: status.subscriptionStatus,
      total_credits_remaining: status.totalCreditsRemaining,
    });
  } catch (error) {
    const managedError = toManagedApiError(error);
    return jsonError(managedError.code, managedError.message, managedError.status);
  }
}
