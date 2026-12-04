"use client";

import { useActionState } from "react";
import { t } from "@aion/i18n";
import { updateProfileAction } from "@/app/actions/auth";
import { initialFormState } from "@/lib/form";
import { Field, FormMessage, SubmitButton } from "./forms";

export function ProfileForm({ displayName, timezone, zones }: { displayName: string; timezone: string; zones: string[] }) {
  const [state, action] = useActionState(updateProfileAction, initialFormState);
  return (
    <form action={action} className="stack" style={{ maxWidth: 420 }}>
      <FormMessage state={state} />
      <Field name="display_name" label={t("auth.displayName")} defaultValue={state.values?.display_name ?? displayName} autoComplete="name" />
      <div className="field">
        <label htmlFor="f-timezone">{t("profile.timezone")}</label>
        <select id="f-timezone" name="timezone" defaultValue={state.values?.timezone ?? timezone}>
          {zones.map((z) => (
            <option key={z} value={z}>
              {z}
            </option>
          ))}
        </select>
      </div>
      <SubmitButton>{t("profile.save")}</SubmitButton>
    </form>
  );
}
