import { router } from "expo-router";
import { useState } from "react";
import { errorMessage, t } from "@aion/i18n";
import { Button, Field, Message, Muted, Screen, Title } from "@/components/ui";
import { useSession } from "@/lib/session";

export default function Signup() {
  const { signup } = useSession();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    setLoading(true);
    setError(null);
    const r = await signup(email.trim(), password, name.trim());
    setLoading(false);
    if (!r.ok) setError(errorMessage(r.code));
  }

  return (
    <Screen>
      <Title>{t("auth.signup")}</Title>
      <Message error={error} />
      <Field label={t("auth.displayName")} value={name} onChangeText={setName} autoComplete="name" />
      <Field label={t("auth.email")} value={email} onChangeText={setEmail} autoCapitalize="none" autoComplete="email" keyboardType="email-address" />
      <Field label={t("auth.password")} value={password} onChangeText={setPassword} secureTextEntry autoComplete="new-password" textContentType="newPassword" />
      <Muted>{t("auth.passwordHint")}</Muted>
      <Button title={t("auth.signup")} onPress={submit} loading={loading} />
      <Muted>{t("auth.hasAccount")}</Muted>
      <Button title={t("auth.login")} variant="ghost" onPress={() => router.replace("/connexion")} />
    </Screen>
  );
}
