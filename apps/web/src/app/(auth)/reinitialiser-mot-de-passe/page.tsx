import Link from "next/link";
import { errorMessage, t } from "@aion/i18n";
import { AuthShell } from "@/components/auth-shell";
import { ResetForm } from "@/components/auth-forms";

export const metadata = { title: t("auth.resetTitle") };

export default async function Page({ searchParams }: { searchParams: Promise<{ jeton?: string }> }) {
  const { jeton } = await searchParams;
  return (
    <AuthShell title={t("auth.resetTitle")}>
      {jeton ? (
        <ResetForm token={jeton} />
      ) : (
        <div className="stack">
          <p role="alert" className="alert alert-error">{errorMessage("reset_token_invalid")}</p>
          <Link href="/mot-de-passe-oublie">{t("auth.forgotSubmit")}</Link>
        </div>
      )}
    </AuthShell>
  );
}
