import { t } from "@aion/i18n";
import { AuthShell } from "@/components/auth-shell";
import { ForgotForm } from "@/components/auth-forms";

export const metadata = { title: t("auth.forgotTitle") };

export default function Page() {
  return (
    <AuthShell title={t("auth.forgotTitle")}>
      <ForgotForm />
    </AuthShell>
  );
}
