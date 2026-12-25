/** Lecture des flux Server-Sent Events renvoyés par l'assistant (Web et mobile). */

export type ChatEvent =
  | { event: "agent"; data: { id: string; name: string; avatar: string; auto: boolean; reason: string } }
  | { event: "start"; data: { model: string; provider: string } }
  | { event: "tool"; data: { name: string } }
  | { event: "delta"; data: { text: string } }
  | { event: "fallback"; data: { from: string; to: string; reason: string } }
  | {
      event: "done";
      data: {
        model: string;
        served_model: string;
        input_tokens: number;
        output_tokens: number;
        cost_usd: number;
        stop_reason: string;
        message_id?: string;
      };
    }
  | { event: "error"; data: { code: string; message: string; message_id?: string } };

/** Découpe un texte SSE déjà reçu en événements ; renvoie aussi le reste incomplet. */
export function splitSse(buffer: string): { events: ChatEvent[]; rest: string } {
  const blocks = buffer.replace(/\r\n/g, "\n").split("\n\n");
  const rest = blocks.pop() ?? "";
  const events: ChatEvent[] = [];
  for (const block of blocks) {
    let name = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) name = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!data.length) continue;
    try {
      events.push({ event: name, data: JSON.parse(data.join("\n")) } as ChatEvent);
    } catch {
      // bloc illisible ignoré
    }
  }
  return { events, rest };
}

/** Lit un flux d'octets SSE et produit les événements au fil de l'eau. */
export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<ChatEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const { events, rest } = splitSse(buffer);
      buffer = rest;
      yield* events;
    }
    const { events } = splitSse(buffer + "\n\n");
    yield* events;
  } finally {
    reader.releaseLock();
  }
}
