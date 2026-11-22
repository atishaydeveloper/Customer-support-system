import type { ChatResponse } from "./support-api";

// Transport-neutral updates. The backend adapter must normalize its events here.
export type ReplyUpdate =
  | { type: "delta"; text: string }
  | { type: "conversation"; id: string }
  | { type: "input_required"; conversationId: string; requiresInput: boolean; metadata: ChatResponse["input_metadata"] }
  | { type: "complete"; response: ChatResponse };

export async function consumeReplyUpdates(
  updates: AsyncIterable<ReplyUpdate>,
  onText: (text: string) => void,
  onUpdate?: (update: ReplyUpdate) => void,
): Promise<ChatResponse> {
  let text = "";
  for await (const update of updates) {
    onUpdate?.(update);
    if (update.type === "delta") {
      text += update.text;
      onText(text);
    } else if (update.type === "complete") {
      // The final backend response is authoritative, not an appended duplicate.
      return { ...update.response, message: update.response.message ?? (text || null) };
    }
  }
  throw new Error("The reply was interrupted. Please try again.");
}

// Today's JSON API emits only a completion. No artificial typing or guessed SSE contract.
export async function* completedReply(
  request: Promise<{ ok: true; data: ChatResponse } | { ok: false; error: string }>,
): AsyncGenerator<ReplyUpdate> {
  const result = await request;
  if (!result.ok) throw new Error(result.error);
  yield { type: "complete", response: result.data };
}