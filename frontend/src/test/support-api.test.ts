import { describe, expect, it } from "vitest";
import { friendlyError, mapHistory, mapReply, canContinueConversation, conversationStoreKey } from "@/lib/support-api";

describe("support api mapping", () => {
  it("shows the reply text", () => {
    expect(mapReply({ conversation_id: "abc", status: "active", message: "Hi" })).toEqual([{ role: "assistant", kind: "text", text: "Hi" }]);
  });
  it("adds an escalation card when status is escalated", () => {
    const r = mapReply({ conversation_id: "abcdef123", status: "escalated", message: "Passing on" });
    expect(r[1]).toEqual({ role: "assistant", kind: "escalation", ticket: "ABCDEF12" });
  });
  it("maps user history to customer messages", () => {
    expect(mapHistory({ conversation_id: "x", status: "active", messages: [{ role: "user", content: "a" }] })).toEqual([{ role: "customer", text: "a" }]);
  });
  it("distinguishes an expired session from denied ownership", () => {
    expect(friendlyError(401, "")).not.toBe(friendlyError(403, ""));
  });
  it("allows continuation across completed requests, interrupts, and escalations, only ending on closed or archived", () => {
    expect(canContinueConversation("awaiting_input", true)).toBe(true);
    expect(canContinueConversation("awaiting_input")).toBe(true);
    expect(canContinueConversation("completed", false)).toBe(true);
    expect(canContinueConversation("completed")).toBe(true);
    expect(canContinueConversation("active")).toBe(true);
    expect(canContinueConversation("escalated")).toBe(true);
    expect(canContinueConversation("closed")).toBe(false);
    expect(canContinueConversation("archived")).toBe(false);
  });
  it("keeps saved conversation references separate for different customers", () => {
    expect(conversationStoreKey("user-a")).not.toBe(conversationStoreKey("user-b"));
  });
  it("does not fabricate an assistant answer when the backend supplies none", () => {
    expect(mapReply({ conversation_id: "abc", status: "completed", message: null })).toEqual([]);
  });
  it("accepts both FastAPI validation error shapes", () => {
    expect(friendlyError(422, JSON.stringify({ detail: "Provide a message or an image." }))).toContain("Provide a message or an image.");
    expect(friendlyError(422, JSON.stringify({ detail: [{ msg: "String should have at most 500 characters" }] }))).toContain("String should have at most 500 characters");
  });
});

import { imageProblem } from "@/lib/support-api";
describe("image attachments", () => {
  it("accepts PNG and JPEG", () => {
    expect(imageProblem("image/png", 1000)).toBeNull();
    expect(imageProblem("image/jpeg", 1000)).toBeNull();
  });
  it("rejects other types", () => {
    expect(imageProblem("image/gif", 1000)).toBe("Please attach a PNG or JPG image.");
  });
  it("rejects images over 5 MB", () => {
    expect(imageProblem("image/png", 5 * 1024 * 1024 + 1)).toBe("That image is larger than 5 MB.");
  });
  it("rejects empty files as the backend does", () => {
    expect(imageProblem("image/png", 0)).not.toBeNull();
  });
  it("restores image_url from history", () => {
    expect(mapHistory({ conversation_id: "x", status: "active", messages: [{ role: "user", content: "a", image_url: "https://i/x.png" }] })).toEqual([{ role: "customer", text: "a", image: "https://i/x.png" }]);
  });
});
