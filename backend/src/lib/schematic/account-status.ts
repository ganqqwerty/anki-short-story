import "server-only";

import type { BillingCreditGrantResponseData } from "@schematichq/schematic-typescript-node/dist/api/types/BillingCreditGrantResponseData";

import { ensureSchematicCustomer } from "@/lib/schematic/customer";
import { getSchematicClient, hasSchematicConfiguration } from "@/lib/schematic/client";

export interface ManagedAccountStatus {
  buyCreditsUrl: string;
  companyId: string | null;
  companyLookupKey: string | null;
  hasManagedAccess: boolean;
  monthlyCreditsRemaining: number;
  planName: string | null;
  portalUrl: string;
  rolloverCreditsRemaining: number;
  subscriptionStatus: string;
  totalCreditsRemaining: number;
}

function summarizeCredits(grants: BillingCreditGrantResponseData[]): {
  monthlyCreditsRemaining: number;
  rolloverCreditsRemaining: number;
  totalCreditsRemaining: number;
} {
  const summary = {
    monthlyCreditsRemaining: 0,
    rolloverCreditsRemaining: 0,
    totalCreditsRemaining: 0,
  };

  for (const grant of grants) {
    const remaining = Number(grant.quantityRemaining ?? 0);
    summary.totalCreditsRemaining += remaining;

    if (grant.grantReason === "purchased" || grant.grantReason === "billing_credit_auto_topup") {
      summary.rolloverCreditsRemaining += remaining;
    } else {
      summary.monthlyCreditsRemaining += remaining;
    }
  }

  return summary;
}

export async function getManagedAccountStatus(
  userId: string,
): Promise<ManagedAccountStatus> {
  const billingPath = "/billing";
  const buyCreditsPath = "/billing?intent=credits";

  if (!hasSchematicConfiguration()) {
    return {
      buyCreditsUrl: buyCreditsPath,
      companyId: null,
      companyLookupKey: null,
      hasManagedAccess: false,
      monthlyCreditsRemaining: 0,
      planName: null,
      portalUrl: billingPath,
      rolloverCreditsRemaining: 0,
      subscriptionStatus: "unconfigured",
      totalCreditsRemaining: 0,
    };
  }

  const company = await ensureSchematicCustomer(userId);
  if (!company) {
    return {
      buyCreditsUrl: buyCreditsPath,
      companyId: null,
      companyLookupKey: null,
      hasManagedAccess: false,
      monthlyCreditsRemaining: 0,
      planName: null,
      portalUrl: billingPath,
      rolloverCreditsRemaining: 0,
      subscriptionStatus: "unconfigured",
      totalCreditsRemaining: 0,
    };
  }

  const client = getSchematicClient();
  const [grantsResponse, subscriptionsResponse] = await Promise.all([
    client.credits.listCompanyGrants({
      companyId: company.companyId,
      limit: 100,
    }),
    client.companies.getActiveCompanySubscription({
      companyId: company.companyId,
      limit: 5,
    }),
  ]);

  const creditSummary = summarizeCredits(grantsResponse.data);
  const activeSubscription = subscriptionsResponse.data[0];
  const planName = activeSubscription?.products[0]?.name ?? null;
  const subscriptionStatus = activeSubscription?.status ?? "inactive";

  return {
    buyCreditsUrl: buyCreditsPath,
    companyId: company.companyId,
    companyLookupKey: company.companyLookupKey,
    hasManagedAccess:
      creditSummary.totalCreditsRemaining > 0 || subscriptionStatus === "active",
    monthlyCreditsRemaining: creditSummary.monthlyCreditsRemaining,
    planName,
    portalUrl: billingPath,
    rolloverCreditsRemaining: creditSummary.rolloverCreditsRemaining,
    subscriptionStatus,
    totalCreditsRemaining: creditSummary.totalCreditsRemaining,
  };
}

