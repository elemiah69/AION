import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { Text, View } from "react-native";
import { SafeAreaProvider, useSafeAreaInsets } from "react-native-safe-area-context";
import { DEMO } from "@/lib/demo";
import { SessionProvider, useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

/** Bandeau permanent de l'aperçu : rien n'est envoyé à un serveur. */
function DemoBanner() {
  const c = useTheme();
  const insets = useSafeAreaInsets();
  if (!DEMO) return null;
  return (
    <View accessibilityRole="text" style={{ backgroundColor: c.warningSoft, paddingTop: insets.top + 6, paddingBottom: 6, paddingHorizontal: 16 }}>
      <Text style={{ color: c.warning, fontSize: 12, fontWeight: "600", textAlign: "center" }}>
        Aperçu de démonstration : aucun serveur. Les comptes créés ici restent dans cette page et disparaissent au rechargement.
      </Text>
    </View>
  );
}

function RootNavigator() {
  const { status } = useSession();
  const c = useTheme();
  if (status === "loading") return null;
  const signedIn = status === "signedIn";
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: c.background } }}>
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="agent/nouveau" />
        <Stack.Screen name="agent/[id]" />
        <Stack.Screen name="conversation/[id]" />
      </Stack.Protected>
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="connexion" />
        <Stack.Screen name="inscription" />
        <Stack.Screen name="mot-de-passe-oublie" />
        <Stack.Screen name="verification" />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <SessionProvider>
        <StatusBar style="auto" />
        <DemoBanner />
        <View style={{ flex: 1 }}>
          <RootNavigator />
        </View>
      </SessionProvider>
    </SafeAreaProvider>
  );
}
