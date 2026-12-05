import { t } from "@aion/i18n";
import { AuthShell } from "@/components/auth-shell";
import { MfaForm } from "@/components/auth-forms";

export const metadata = { title: t("auth.mfaTitle") };

export default function Page() {
  return (
    <AuthShell title={t("auth.mfaTitle")}>
      <MfaForm />
    </AuthShell>
  );
}
