import { t } from "@aion/i18n";
import { AuthShell } from "@/components/auth-shell";
import { SignupForm } from "@/components/auth-forms";

export const metadata = { title: t("auth.signup") };

export default function Page() {
  return (
    <AuthShell title={t("auth.signup")}>
      <SignupForm />
    </AuthShell>
  );
}
