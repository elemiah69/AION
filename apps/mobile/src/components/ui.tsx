import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type TextInputProps, type ViewStyle } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { fontSize, minTouchTarget, radius, spacing } from "@aion/ui-tokens";
import { useTheme } from "@/lib/theme";

export function Screen({ children }: { children: React.ReactNode }) {
  const c = useTheme();
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.background }} edges={["top", "left", "right"]}>
      <ScrollView contentContainerStyle={{ padding: spacing.xl, gap: spacing.lg }} keyboardShouldPersistTaps="handled">
        {children}
      </ScrollView>
    </SafeAreaView>
  );
}

export function Title({ children }: { children: React.ReactNode }) {
  const c = useTheme();
  return (
    <Text accessibilityRole="header" style={{ color: c.text, fontSize: fontSize.xxl, fontWeight: "700" }}>
      {children}
    </Text>
  );
}

export function Muted({ children }: { children: React.ReactNode }) {
  const c = useTheme();
  return <Text style={{ color: c.textMuted, fontSize: fontSize.md, lineHeight: 21 }}>{children}</Text>;
}

/** Texte de lien (à placer dans un <Link> d'expo-router). */
export function LinkText({ children }: { children: React.ReactNode }) {
  const c = useTheme();
  return <Text style={{ color: c.accent, fontSize: fontSize.md, fontWeight: "600" }}>{children}</Text>;
}

export function Field({ label, ...props }: TextInputProps & { label: string }) {
  const c = useTheme();
  return (
    <View style={{ gap: 6 }}>
      <Text style={{ color: c.text, fontSize: fontSize.sm, fontWeight: "600" }}>{label}</Text>
      <TextInput
        accessibilityLabel={label}
        placeholderTextColor={c.textMuted}
        style={[styles.input, { color: c.text, backgroundColor: c.surface, borderColor: c.border }]}
        {...props}
      />
    </View>
  );
}

export function Button({
  title,
  onPress,
  loading,
  variant = "primary",
}: {
  title: string;
  onPress: () => void;
  loading?: boolean;
  variant?: "primary" | "ghost";
}) {
  const c = useTheme();
  const primary = variant === "primary";
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ busy: loading, disabled: loading }}
      disabled={loading}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        {
          backgroundColor: primary ? (pressed ? c.accentHover : c.accent) : c.surface,
          borderColor: primary ? "transparent" : c.border,
          opacity: loading ? 0.7 : 1,
        },
      ]}
    >
      {loading ? (
        <ActivityIndicator color={primary ? c.onAccent : c.text} />
      ) : (
        <Text style={{ color: primary ? c.onAccent : c.text, fontWeight: "600", fontSize: fontSize.md }}>{title}</Text>
      )}
    </Pressable>
  );
}

export function Message({ error, success }: { error?: string | null; success?: string | null }) {
  const c = useTheme();
  if (!error && !success) return null;
  return (
    <View
      accessibilityLiveRegion="polite"
      accessibilityRole={error ? "alert" : "text"}
      style={{ backgroundColor: error ? c.dangerSoft : c.successSoft, borderRadius: radius.md, padding: spacing.md }}
    >
      <Text style={{ color: error ? c.danger : c.success }}>{error ?? success}</Text>
    </View>
  );
}

export function Card({ title, children, style }: { title?: string; children?: React.ReactNode; style?: ViewStyle }) {
  const c = useTheme();
  return (
    <View style={[{ backgroundColor: c.surface, borderColor: c.border, borderWidth: 1, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.sm }, style]}>
      {title ? <Text style={{ color: c.text, fontSize: fontSize.lg, fontWeight: "600" }}>{title}</Text> : null}
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  input: { minHeight: minTouchTarget + 4, borderWidth: 1, borderRadius: radius.md, paddingHorizontal: 14, fontSize: fontSize.md },
  button: { minHeight: minTouchTarget + 4, borderRadius: radius.md, borderWidth: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.lg },
});

