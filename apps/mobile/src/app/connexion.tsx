import { Link, router } from "expo-router";
import { useState } from "react";
import { errorMessage, t } from "@aion/i18n";
import { Button, Field, LinkText, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";

export default function Login() {
  const { login } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    setError(null);
    const r = await login(email.trim(), password);
    setLoading(false);
    if (r.ok) return;
    if ("mfaToken" in r) return router.push({ pathname: "/verification", params: { jeton: r.mfaToken } });
    setError(errorMessage(r.code));
  }

  return (
    <Screen>
      <Title>{t("app.name")}</Title>
      <Muted>{t("app.tagline")}</Muted>
      <Message error={error} />
      <Field label={t("auth.email")} value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email" keyboardType="email-address" textContentType="emailAddress" />
      <Field label={t("auth.password")} value={password} onChangeText={setPassword} secureTextEntry autoComplete="current-password" textContentType="password" />
      <Button title={t("auth.login")} onPress={submit} loading={loading} />
      <Link href="/mot-de-passe-oublie">
        <LinkText>{t("auth.forgot")}</LinkText>
      </Link>
      <Muted>{t("auth.noAccount")}</Muted>
      <Button title={t("auth.signup")} variant="ghost" onPress={() => router.push("/inscription")} />
    </Screen>
  );
}
