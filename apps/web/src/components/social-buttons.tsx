"use client";

import { useEffect, useRef, useState } from "react";
import { t } from "@aion/i18n";
import { oauthAction } from "@/app/actions/auth";
import type { FormState } from "@/lib/form";

/*
 * Boutons Google et Apple. Chacun n'apparaît que si son identifiant public est configuré :
 * sans configuration, aucun bouton factice n'est affiché. Le jeton d'identité obtenu est
 * transmis à une action serveur, qui le fait vérifier par l'API.
 */

const GOOGLE_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID ?? "";
const APPLE_ID = process.env.NEXT_PUBLIC_APPLE_SERVICE_ID ?? "";
const APPLE_REDIRECT = process.env.NEXT_PUBLIC_APPLE_REDIRECT_URI ?? "";

type GoogleApi = {
  accounts: {
    id: {
      initialize(o: { client_id: string; callback: (r: { credential: string }) => void }): void;
      renderButton(el: HTMLElement, o: Record<string, unknown>): void;
    };
  };
};
type AppleApi = {
  auth: {
    init(o: Record<string, unknown>): void;
    signIn(): Promise<{ authorization: { id_token: string } }>;
  };
};

function loadScript(src: string): Promise<void> {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[src="${src}"]`)) return resolve();
    const s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error(src));
    document.head.appendChild(s);
  });
}

export function hasSocialLogin() {
  return Boolean(GOOGLE_ID || (APPLE_ID && APPLE_REDIRECT));
}

export function SocialButtons() {
  const googleRef = useRef<HTMLDivElement>(null);
  const [state, setState] = useState<FormState>({});

  useEffect(() => {
    if (!GOOGLE_ID || !googleRef.current) return;
    const el = googleRef.current;
    loadScript("https://accounts.google.com/gsi/client")
      .then(() => {
        const google = (window as unknown as { google: GoogleApi }).google;
        google.accounts.id.initialize({
          client_id: GOOGLE_ID,
          callback: async ({ credential }) => setState(await oauthAction("google", credential)),
        });
        google.accounts.id.renderButton(el, { theme: "outline", size: "large", text: "continue_with", width: 400 });
      })
      .catch(() => setState({ error: t("error.network") }));
  }, []);

  async function apple() {
    try {
      await loadScript("https://appleid.cdn-apple.com/appleauth/static/jsapi/appleid/1/fr_FR/appleid.auth.js");
      const AppleID = (window as unknown as { AppleID: AppleApi }).AppleID;
      AppleID.auth.init({ clientId: APPLE_ID, scope: "name email", redirectURI: APPLE_REDIRECT, usePopup: true });
      const res = await AppleID.auth.signIn();
      setState(await oauthAction("apple", res.authorization.id_token));
    } catch {
      setState({ error: t("error.oidc_invalid") });
    }
  }

  if (!hasSocialLogin()) return null;
  return (
    <div className="stack">
      {GOOGLE_ID ? <div ref={googleRef} aria-label={t("auth.google")} /> : null}
      {APPLE_ID && APPLE_REDIRECT ? (
        <button type="button" className="btn btn-ghost btn-block" onClick={apple}>
          {t("auth.apple")}
        </button>
      ) : null}
      {state.error ? <p role="alert" className="alert alert-error">{state.error}</p> : null}
      <div className="divider">{t("auth.or")}</div>
    </div>
  );
}
