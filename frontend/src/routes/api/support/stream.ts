import { createFileRoute } from "@tanstack/react-router";
import { proxySupportStream } from "@/lib/support-stream-proxy";

export const Route = createFileRoute("/api/support/stream")({
  server: { handlers: { POST: ({ request }) => proxySupportStream(request) } },
});