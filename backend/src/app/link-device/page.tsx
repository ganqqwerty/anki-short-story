import { redirect } from "next/navigation";

import { auth } from "@/auth";

import { approveDeviceAction } from "./actions";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function LinkDevicePage(props: {
  searchParams: SearchParams;
}) {
  const session = await auth();
  if (!session?.user?.id) {
    redirect("/login?redirectTo=/link-device");
  }

  const searchParams = await props.searchParams;
  const message =
    typeof searchParams.message === "string" ? searchParams.message : null;
  const ok = searchParams.ok === "1";
  const prefilledCode =
    typeof searchParams.user_code === "string" ? searchParams.user_code : "";

  return (
    <>
      <section className="hero">
        <p className="eyebrow">Device link</p>
        <h2>Approve an Anki desktop sign-in.</h2>
        <p className="muted">
          Paste the code shown in Anki, then return to the add-on so it can finish the device-link flow.
        </p>
        {message ? (
          <p className="pill">{message}</p>
        ) : null}
        {ok ? (
          <p className="notice muted">
            The device is approved. Go back to the add-on and let it finish polling.
          </p>
        ) : null}
      </section>

      <form action={approveDeviceAction} className="card stack">
        <label className="field">
          <span>Device code</span>
          <input
            defaultValue={prefilledCode}
            name="user_code"
            placeholder="ABCD-EFGH"
            required
            type="text"
          />
        </label>
        <button className="button" type="submit">
          Approve device
        </button>
      </form>
    </>
  );
}

