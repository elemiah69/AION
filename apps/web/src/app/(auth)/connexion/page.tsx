import { t } from "@aion/i18n";
import { AuthShell } from "@/components/auth-shell";
import { LoginForm } from "@/components/auth-forms";

export const metadata = { title: t("auth.login") };

export default function Page() {
  return (
    <AuthShell title={t("auth.login")}>
      <LoginForm />
    </AuthShell>
  );
}
