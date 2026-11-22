import { imageProblem } from "./support-api";

export type SupportImage = { name: string; type: string; base64: string };

export function validateImage(image: SupportImage | null | undefined): SupportImage | null {
  if (!image) return null;
  if (typeof image.base64 !== "string" || image.base64.length % 4 !== 0 || !/^[A-Za-z0-9+/]*={0,2}$/.test(image.base64)) {
    throw new Error("Invalid image upload. Please choose the image again.");
  }
  const padding = image.base64.endsWith("==") ? 2 : image.base64.endsWith("=") ? 1 : 0;
  const size = image.base64.length * 3 / 4 - padding;
  const problem = imageProblem(image.type, size);
  if (problem) throw new Error(problem);
  return { name: image.name || "screenshot", type: image.type, base64: image.base64 };
}

export function validateMessage(value: unknown, hasImage: boolean): string {
  const text = typeof value === "string" ? value.trim() : "";
  if (text.length > 500) throw new Error("Please keep your message under 500 characters.");
  if (!text && !hasImage) throw new Error("Provide a message or an image.");
  return text;
}

// Preserve the backend's JSON/multipart contract and let fetch set the boundary.
export function supportRequestBody(fields: Record<string, string>, image: SupportImage | null): RequestInit {
  if (!image) return { method: "POST", body: JSON.stringify(fields) };
  const form = new FormData();
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  const bytes = Uint8Array.from(atob(image.base64), (char) => char.charCodeAt(0));
  form.append("image", new Blob([bytes], { type: image.type }), image.name);
  return { method: "POST", body: form };
}