import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { BillingEmbed } from "@/components/billing-embed";
import { getEnv } from "@/env";
import { issueSchematicTemporaryAccessToken } from "@/lib/schematic/customer";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function BillingPage(props: {
  searchParams: SearchParams;
}) {
  const session = await auth();
  if (!session?.user?.id) {
    redirect("/login?redirectTo=/billing");
  }

  const env = getEnv();
  const searchParams = await props.searchParams;
  const intent = searchParams.intent;
  const componentId =
    intent === "credits" && env.SCHEMATIC_CREDIT_CHECKOUT_COMPONENT_ID
      ? env.SCHEMATIC_CREDIT_CHECKOUT_COMPONENT_ID
      : env.SCHEMATIC_CUSTOMER_PORTAL_COMPONENT_ID;
  const accessToken = await issueSchematicTemporaryAccessToken(session.user.id);

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Billing</p>
        <h2>Manage your subscription and top up managed credits.</h2>
        <p className="muted">
          Top-up credits roll over until consumed. Monthly plan credits reset each cycle.
        </p>
      </section>

      <BillingEmbed
        accessToken={accessToken}
        componentId={componentId}
        publishableKey={env.NEXT_PUBLIC_SCHEMATIC_PUBLISHABLE_KEY}
      />
    </>
  );
}

