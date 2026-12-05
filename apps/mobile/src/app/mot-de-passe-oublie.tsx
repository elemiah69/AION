import { Link } from "expo-router";
import { useState } from "react";
import { errorMessage, t } from "@aion/i18n";
import { Button, Field, LinkText, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";

/** Le lien reçu par e-mail ouvre la page Web de réinitialisation. */
export default function Forgot() {
  const { forgot } = useSession();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    const code = await forgot(email.trim());
    setLoading(false);
    setError(code ? errorMessage(code) : null);
    setSent(!code);
  }

  return (
    <Screen>
      <Title>{t("auth.forgotTitle")}</Title>
      <Muted>{t("auth.forgotHelp")}</Muted>
      <Message error={error} success={sent ? t("auth.forgotSent") : null} />
      <Field label={t("auth.email")} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" />
      <Button title={t("auth.forgotSubmit")} onPress={submit} loading={loading} />
      <Link href="/connexion">
        <LinkText>{t("auth.backToLogin")}</LinkText>
      </Link>
    </Screen>
  );
}
