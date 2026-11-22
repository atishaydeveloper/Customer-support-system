import { describe, expect, it } from "vitest";
import { completedReply, consumeReplyUpdates, type ReplyUpdate } from "@/lib/support-replies";

async function* updates(...events: ReplyUpdate[]) {
  yield* events;
}

describe("incremental customer replies", () => {
  it("shows each incoming word without replacing earlier words", async () => {
    const seen: string[] = [];
    const result = await consumeReplyUpdates(updates(
      { type: "delta", text: "Your " },
      { type: "delta", text: "order " },
      { type: "delta", text: "shipped." },
      { type: "complete", response: { conversation_id: "c1", status: "awaiting_input" } },
    ), (text) => seen.push(text));
    expect(seen).toEqual(["Your ", "Your order ", "Your order shipped."]);
    expect(result.message).toBe("Your order shipped.");
    expect(result.conversation_id).toBe("c1");
  });

  it("uses the final response without duplicating streamed text", async () => {
    const result = await consumeReplyUpdates(updates(
      { type: "delta", text: "Checking" },
      { type: "complete", response: { conversation_id: "c2", status: "active", message: "Checked." } },
    ), () => {});
    expect(result.message).toBe("Checked.");
  });

  it("preserves current JSON replies without pretending they stream", async () => {
    const seen: string[] = [];
    const response = { conversation_id: "c3", status: "active", message: "Hello" };
    const result = await consumeReplyUpdates(completedReply(Promise.resolve({ ok: true, data: response })), (text) => seen.push(text));
    expect(result).toEqual(response);
    expect(seen).toEqual([]);
  });

  it("does not treat an interrupted stream as a completed reply", async () => {
    await expect(consumeReplyUpdates(updates({ type: "delta", text: "Partial" }), () => {})).rejects.toThrow("interrupted");
  });

  it("preserves API errors for the existing retry flow", async () => {
    await expect(consumeReplyUpdates(completedReply(Promise.resolve({ ok: false, error: "Service unavailable" })), () => {})).rejects.toThrow("Service unavailable");
  });
});