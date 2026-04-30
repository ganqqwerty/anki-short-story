import Link from "next/link";
import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { listManagedModels } from "@/lib/managed/model-catalog";
import { getManagedAccountStatus } from "@/lib/schematic/account-status";

import { revokeApiSessionsAction, signOutAction } from "./actions";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function AccountPage(props: {
  searchParams: SearchParams;
}) {
  const session = await auth();
  if (!session?.user?.id) {
    redirect("/login?redirectTo=/account");
  }

  const searchParams = await props.searchParams;
  const [status, models] = await Promise.all([
    getManagedAccountStatus(session.user.id),
    Promise.resolve(listManagedModels()),
  ]);

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Account</p>
        <h2>{session.user.name ?? session.user.email ?? "Signed-in user"}</h2>
        <p className="muted">
          This account can use managed generation while keep-your-own-key stays
          independent in the desktop app.
        </p>
        {searchParams.revoked === "1" ? (
          <p className="pill">All API refresh sessions were revoked.</p>
        ) : null}
      </section>

      <section className="grid grid--two">
        <div className="card stack">
          <h3>Billing status</h3>
          <div className="metric">
            <span>Plan</span>
            <strong>{status.planName ?? "No active plan"}</strong>
          </div>
          <div className="metric">
            <span>Subscription</span>
            <strong>{status.subscriptionStatus}</strong>
          </div>
          <div className="metric">
            <span>Monthly credits</span>
            <strong>{status.monthlyCreditsRemaining.toFixed(2)}</strong>
          </div>
          <div className="metric">
            <span>Rollover top-ups</span>
            <strong>{status.rolloverCreditsRemaining.toFixed(2)}</strong>
          </div>
          <div className="metric">
            <span>Total available</span>
            <strong>{status.totalCreditsRemaining.toFixed(2)}</strong>
          </div>
          <div className="row">
            <Link className="button" href={status.portalUrl}>
              Open billing portal
            </Link>
            <Link className="buttonGhost" href={status.buyCreditsUrl}>
              Buy more credits
            </Link>
          </div>
        </div>

        <div className="card stack">
          <h3>Managed model catalog</h3>
          <ul className="list">
            {models.map((model) => (
              <li key={model.modelKey} className="metric">
                <span>{model.label}</span>
                <span className="muted">{model.modelKey}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="grid grid--two">
        <form action={revokeApiSessionsAction} className="card stack">
          <h3>Revoke Anki device sessions</h3>
          <p className="muted">
            This invalidates every refresh token issued to the desktop app.
          </p>
          <button className="buttonGhost" type="submit">
            Revoke API sessions
          </button>
        </form>

        <form action={signOutAction} className="card stack">
          <h3>Sign out</h3>
          <p className="muted">
            Browser sign-out does not affect BYOK usage in the add-on.
          </p>
          <button className="buttonGhost" type="submit">
            Sign out
          </button>
        </form>
      </section>
    </>
  );
}

