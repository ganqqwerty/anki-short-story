"use client";

import { EmbedProvider, SchematicEmbed } from "@schematichq/schematic-components";

interface BillingEmbedProps {
  accessToken: string | null;
  componentId: string;
  publishableKey: string;
}

export function BillingEmbed({
  accessToken,
  componentId,
  publishableKey,
}: BillingEmbedProps) {
  if (!accessToken || !componentId || !publishableKey) {
    return (
      <div className="card">
        <h2>Billing embed is not configured</h2>
        <p>
          Add the Schematic publishable key, component id, and secret key to render
          the hosted billing UI here.
        </p>
      </div>
    );
  }

  return (
    <EmbedProvider apiKey={publishableKey}>
      <SchematicEmbed accessToken={accessToken} id={componentId} />
    </EmbedProvider>
  );
}

