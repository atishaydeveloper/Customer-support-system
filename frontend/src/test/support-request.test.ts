import { describe, expect, it } from "vitest";
import { MAX_IMAGE_BYTES } from "@/lib/support-api";
import { supportRequestBody, validateImage, validateMessage } from "@/lib/support-request";

describe("FastAPI request compatibility", () => {
  it("keeps text-only requests as JSON", () => {
    const request = supportRequestBody({ message: "Where is my order?" }, null);
    expect(request.method).toBe("POST");
    expect(request.body).toBe(JSON.stringify({ message: "Where is my order?" }));
  });
  it("sends text and an image in the exact create multipart fields", () => {
    const request = supportRequestBody({ message: "Checkout failed" }, { name: "screen.png", type: "image/png", base64: "YQ==" });
    if (!(request.body instanceof FormData)) throw new Error("Expected multipart");
    expect(Array.from(request.body.keys())).toEqual(["message", "image"]);
    expect(request.body.get("message")).toBe("Checkout failed");
    const image = request.body.get("image");
    if (!(image instanceof File)) throw new Error("Expected image file");
    expect(image.name).toBe("screen.png");
    expect(image.type).toBe("image/png");
    expect(image.size).toBe(1);
    expect(request.headers).toBeUndefined();
  });
  it("sends image-only continuation with its conversation ID and empty message", () => {
    const request = supportRequestBody({ conversation_id: "case-123", message: "" }, { name: "screen.jpg", type: "image/jpeg", base64: "YWI=" });
    if (!(request.body instanceof FormData)) throw new Error("Expected multipart");
    expect(Array.from(request.body.keys())).toEqual(["conversation_id", "message", "image"]);
    expect(request.body.get("conversation_id")).toBe("case-123");
    expect(request.body.get("message")).toBe("");
  });
  it("accepts exactly 5 MB including base64 padding", () => {
    const image = { name: "limit.png", type: "image/png", base64: Buffer.alloc(MAX_IMAGE_BYTES).toString("base64") };
    expect(validateImage(image)?.base64).toBe(image.base64);
  });
  it("rejects 5 MB plus one byte", () => {
    expect(() => validateImage({ name: "large.jpg", type: "image/jpeg", base64: Buffer.alloc(MAX_IMAGE_BYTES + 1).toString("base64") })).toThrow();
  });
  it("rejects malformed encoded images", () => {
    expect(() => validateImage({ name: "bad.png", type: "image/png", base64: "%%%=" })).toThrow();
  });
  it("accepts image-only input but rejects completely empty input", () => {
    expect(validateMessage("", true)).toBe("");
    expect(() => validateMessage("", false)).toThrow();
  });
  it("accepts 500 characters without truncation and rejects 501", () => {
    expect(validateMessage("a".repeat(500), false)).toHaveLength(500);
    expect(() => validateMessage("a".repeat(501), false)).toThrow();
  });
});