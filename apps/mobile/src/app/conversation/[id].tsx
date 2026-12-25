import { useEffect, useRef, useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View, type ScrollViewInstance } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { router, useLocalSearchParams } from "expo-router";
import { readSse, type ChatMessage } from "@aion/api-client";
import { errorMessage, t } from "@aion/i18n";
import { fontSize, minTouchTarget, radius, spacing } from "@aion/ui-tokens";
import { LinkText, Message } from "@/components/ui";
import { useSession } from "@/lib/session";
import { useTheme } from "@/lib/theme";

interface Bubble {
  key: string;
  role: "user" | "assistant";
  content: string;
  agent?: string;
  meta?: string;
  status: "ok" | "error" | "interrupted" | "streaming";
}

const usd = (n: number) => `${n.toLocaleString("fr-FR", { maximumFractionDigits: 4 })} $`;

function fromMessage(m: ChatMessage): Bubble {
  return {
    key: m.id,
    role: m.role,
    content: m.status === "error" && m.error_code && m.error_code !== "demo_mode" ? errorMessage(m.error_code) : m.content,
    agent: m.agent ? `${m.agent.avatar} ${m.agent.name}` : undefined,
    meta: m.status === "interrupted" ? t("assistant.interrupted") : m.model && m.status === "ok" ? t("assistant.cost", { model: m.model, cost: usd(m.cost_usd) }) : undefined,
    status: m.status,
  };
}

export default function ConversationScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { api, streamPost } = useSession();
  const c = useTheme();
  const [title, setTitle] = useState("");
  const [bubbles, setBubbles] = useState<Bubble[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const scroll = useRef<ScrollViewInstance>(null);
  const abort = useRef<AbortController | null>(null);

  useEffect(() => {
    api
      .GET("/api/v1/conversations/{conversation_id}", { params: { path: { conversation_id: id } } })
      .then(({ data, error: e }) => {
        if (!data) return setError(errorMessage((e as { code?: string })?.code));
        setTitle(data.title);
        setBubbles(data.messages.map(fromMessage));
      })
      .catch(() => setError(errorMessage("network")));
  }, [api, id]);

  const patchLast = (fn: (b: Bubble) => Bubble) => setBubbles((list) => [...list.slice(0, -1), fn(list[list.length - 1]!)]);

  async function send() {
    const content = text.trim();
    if (!content || busy) return;
    setText("");
    setError(null);
    setBusy(true);
    setStatus(t("assistant.choosing"));
    const key = `local-${Date.now()}`;
    setBubbles((list) => [...list, { key: `${key}-u`, role: "user", content, status: "ok" }]);
    if (!title || title === "Nouvelle conversation") setTitle(content.slice(0, 60));
    const controller = new AbortController();
    abort.current = controller;
    try {
      const r = await streamPost(`/api/v1/conversations/${id}/messages`, { content }, controller.signal);
      if (!r.ok || !r.body) {
        const body = (await r.json().catch(() => ({}))) as { code?: string };
        setBubbles((list) => list.slice(0, -1));
        setText(content);
        setError(errorMessage(body.code));
        return;
      }
      setBubbles((list) => [...list, { key: `${key}-a`, role: "assistant", content: "", status: "streaming" }]);
      for await (const ev of readSse(r.body)) {
        if (ev.event === "agent") {
          patchLast((b) => ({ ...b, agent: `${ev.data.avatar} ${ev.data.name}` }));
          setStatus(t("assistant.thinking", { agent: ev.data.name }));
        } else if (ev.event === "tool") {
          setStatus(t(ev.data.name === "consulter_agenda" ? "assistant.readingCalendar" : "assistant.readingMail"));
        } else if (ev.event === "delta") {
          patchLast((b) => ({ ...b, content: b.content + ev.data.text }));
        } else if (ev.event === "fallback") {
          patchLast((b) => ({ ...b, meta: t("assistant.fallback", { model: ev.data.to }) }));
        } else if (ev.event === "done") {
          patchLast((b) => ({ ...b, status: "ok", meta: t("assistant.cost", { model: ev.data.served_model || ev.data.model, cost: usd(ev.data.cost_usd) }) }));
        } else if (ev.event === "error") {
          const msg = ev.data.code === "demo_mode" ? ev.data.message : errorMessage(ev.data.code);
          patchLast((b) => ({ ...b, status: "error", content: b.content || msg }));
        }
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") setError(errorMessage("network"));
    } finally {
      setBubbles((list) => list.map((b) => (b.status === "streaming" ? { ...b, status: "interrupted", meta: t("assistant.interrupted") } : b)));
      setBusy(false);
      setStatus(null);
      abort.current = null;
    }
  }

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: c.background }} edges={["top", "left", "right", "bottom"]}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <View style={{ paddingHorizontal: spacing.xl, paddingVertical: spacing.md, gap: 4, borderBottomWidth: 1, borderBottomColor: c.border }}>
          <Text accessibilityRole="link" onPress={() => router.back()}>
            <LinkText>‹ {t("assistant.title")}</LinkText>
          </Text>
          <Text accessibilityRole="header" numberOfLines={1} style={{ color: c.text, fontSize: fontSize.lg, fontWeight: "700" }}>
            {title || t("assistant.new")}
          </Text>
        </View>
        <ScrollView ref={scroll} contentContainerStyle={{ padding: spacing.xl, gap: spacing.md }} onContentSizeChange={() => scroll.current?.scrollToEnd({ animated: true })}>
          {bubbles.length === 0 ? (
            <Text style={{ color: c.textMuted, fontSize: fontSize.md, lineHeight: 21 }}>{t("assistant.welcome")}</Text>
          ) : null}
          {bubbles.map((b) => {
            const mine = b.role === "user";
            return (
              <View
                key={b.key}
                style={{
                  alignSelf: mine ? "flex-end" : "flex-start",
                  maxWidth: "88%",
                  padding: spacing.md,
                  borderRadius: radius.lg,
                  backgroundColor: mine ? c.accent : c.surface,
                  borderWidth: mine ? 0 : 1,
                  borderColor: b.status === "error" ? c.danger : c.border,
                  gap: 6,
                }}
              >
                {b.agent ? <Text style={{ color: c.textMuted, fontSize: fontSize.xs, fontWeight: "600" }}>{b.agent}</Text> : null}
                <Text selectable style={{ color: mine ? c.onAccent : b.status === "error" ? c.danger : c.text, fontSize: fontSize.md, lineHeight: 22 }}>
                  {b.content || (b.status === "streaming" ? "…" : "")}
                </Text>
                {b.meta ? <Text style={{ color: c.textMuted, fontSize: fontSize.xs }}>{b.meta}</Text> : null}
              </View>
            );
          })}
        </ScrollView>
        <View style={{ paddingHorizontal: spacing.xl, gap: spacing.sm, paddingBottom: spacing.md }}>
          <Message error={error} />
          {status ? <Text style={{ color: c.textMuted, fontSize: fontSize.xs }}>{status}</Text> : null}
          <View style={{ flexDirection: "row", gap: spacing.sm, alignItems: "flex-end" }}>
            <TextInput
              accessibilityLabel={t("assistant.placeholder")}
              placeholder={t("assistant.placeholder")}
              placeholderTextColor={c.textMuted}
              value={text}
              onChangeText={setText}
              multiline
              maxLength={20000}
              style={{ flex: 1, minHeight: minTouchTarget + 4, maxHeight: 140, borderWidth: 1, borderColor: c.border, borderRadius: radius.md, paddingHorizontal: 14, paddingTop: 12, paddingBottom: 12, color: c.text, backgroundColor: c.surface, fontSize: fontSize.md }}
            />
            <Pressable
              accessibilityRole="button"
              onPress={() => (busy ? abort.current?.abort() : void send())}
              disabled={!busy && !text.trim()}
              style={{ minHeight: minTouchTarget + 4, paddingHorizontal: spacing.lg, borderRadius: radius.md, justifyContent: "center", backgroundColor: busy ? c.surface : c.accent, borderWidth: 1, borderColor: busy ? c.border : "transparent", opacity: !busy && !text.trim() ? 0.5 : 1 }}
            >
              <Text style={{ color: busy ? c.text : c.onAccent, fontWeight: "600" }}>{busy ? t("assistant.stop") : t("assistant.send")}</Text>
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
