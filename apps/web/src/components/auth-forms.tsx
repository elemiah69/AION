"use client";

import Link from "next/link";
import { useActionState } from "react";
import { t } from "@aion/i18n";
import { forgotAction, loginAction, mfaAction, resetAction, signupAction } from "@/app/actions/auth";
import { initialFormState } from "@/lib/form";
import { Field, FormMessage, SubmitButton } from "./forms";
import { SocialButtons } from "./social-buttons";

export function LoginForm() {
  const [state, action] = useActionState(loginAction, initialFormState);
  return (
    <>
      <SocialButtons />
      <form action={action} className="stack">
        <FormMessage state={state} />
        <Field name="email" label={t("auth.email")} type="email" autoComplete="email" inputMode="email" defaultValue={state.values?.email} />
        <Field name="password" label={t("auth.password")} type="password" autoComplete="current-password" />
        <Link href="/mot-de-passe-oublie">{t("auth.forgot")}</Link>
        <SubmitButton>{t("auth.login")}</SubmitButton>
      </form>
      <p className="muted">
        {t("auth.noAccount")} <Link href="/inscription">{t("auth.signup")}</Link>
      </p>
    </>
  );
}

export function SignupForm() {
  const [state, action] = useActionState(signupAction, initialFormState);
  return (
    <>
      <SocialButtons />
      <form action={action} className="stack">
        <FormMessage state={state} />
        <Field name="display_name" label={t("auth.displayName")} autoComplete="name" defaultValue={state.values?.display_name} />
        <Field name="email" label={t("auth.email")} type="email" autoComplete="email" inputMode="email" defaultValue={state.values?.email} />
        <Field
          name="password"
          label={t("auth.password")}
          type="password"
          autoComplete="new-password"
          minLength={12}
          hint={t("auth.passwordHint")}
        />
        <SubmitButton>{t("auth.signup")}</SubmitButton>
      </form>
      <p className="muted">
        {t("auth.hasAccount")} <Link href="/connexion">{t("auth.login")}</Link>
      </p>
    </>
  );
}

export function MfaForm() {
  const [state, action] = useActionState(mfaAction, initialFormState);
  return (
    <form action={action} className="stack">
      <FormMessage state={state} />
      <Field name="code" label={t("auth.mfaCode")} inputMode="numeric" autoComplete="one-time-code" pattern="\d{6}" />
      <SubmitButton>{t("auth.mfaSubmit")}</SubmitButton>
      <Link href="/connexion">{t("auth.backToLogin")}</Link>
    </form>
  );
}

export function ForgotForm() {
  const [state, action] = useActionState(forgotAction, initialFormState);
  return (
    <form action={action} className="stack">
      <p className="muted">{t("auth.forgotHelp")}</p>
      <FormMessage state={state} />
      <Field name="email" label={t("auth.email")} type="email" autoComplete="email" inputMode="email" defaultValue={state.values?.email} />
      <SubmitButton>{t("auth.forgotSubmit")}</SubmitButton>
      <Link href="/connexion">{t("auth.backToLogin")}</Link>
    </form>
  );
}

export function ResetForm({ token }: { token: string }) {
  const [state, action] = useActionState(resetAction, initialFormState);
  if (state.success) {
    return (
      <div className="stack">
        <FormMessage state={state} />
        <Link className="btn btn-primary btn-block" href="/connexion">
          {t("auth.login")}
        </Link>
      </div>
    );
  }
  return (
    <form action={action} className="stack">
      <FormMessage state={state} />
      <input type="hidden" name="token" value={token} />
      <Field
        name="password"
        label={t("auth.password")}
        type="password"
        autoComplete="new-password"
        minLength={12}
        hint={t("auth.passwordHint")}
      />
      <SubmitButton>{t("auth.resetSubmit")}</SubmitButton>
    </form>
  );
}
