import { getEnv } from "@/env";

import { signInWithEmail, signInWithGoogle } from "./actions";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function LoginPage(props: {
  searchParams: SearchParams;
}) {
  const env = getEnv();
  const searchParams = await props.searchParams;
  const redirectTo =
    typeof searchParams.redirectTo === "string" ? searchParams.redirectTo : "/account";
  const sent = searchParams.sent === "1";

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Hosted access</p>
        <h2>Sign in to manage billing and connect your Anki app.</h2>
        <p className="muted">
          Managed generation runs through this backend, while bring-your-own-key
          stays available inside the add-on.
        </p>
        {sent ? (
          <p className="pill">Magic link sent. Check your inbox to continue.</p>
        ) : null}
      </section>

      <section className="grid grid--two">
        <form action={signInWithGoogle} className="card stack">
          <h3>Continue with Google</h3>
          <p className="muted">
            Recommended for the fastest desktop onboarding.
          </p>
          <input name="redirectTo" type="hidden" value={redirectTo} />
          <button className="button" disabled={!env.AUTH_GOOGLE_ID} type="submit">
            {env.AUTH_GOOGLE_ID ? "Sign in with Google" : "Google sign-in not configured"}
          </button>
        </form>

        <form action={signInWithEmail} className="card stack">
          <h3>Email magic link</h3>
          <p className="muted">
            Send a one-time login link without creating a password.
          </p>
          <input name="redirectTo" type="hidden" value={redirectTo} />
          <label className="field">
            <span>Email</span>
            <input name="email" placeholder="you@example.com" required type="email" />
          </label>
          <button className="buttonGhost" disabled={!env.AUTH_SMTP_HOST} type="submit">
            {env.AUTH_SMTP_HOST ? "Send magic link" : "Email sign-in not configured"}
          </button>
        </form>
      </section>
    </>
  );
}

