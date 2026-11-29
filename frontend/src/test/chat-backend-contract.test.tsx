import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ChatPanel } from "@/components/support/ChatPanel";
import { continueConversation, getConversation, startConversation } from "@/lib/support-api.functions";
import { conversationStoreKey } from "@/lib/support-api";

vi.mock("@/lib/customer-auth", () => ({
  useCustomerSession: () => ({ session: { user: { id: "customer-a" } }, ready: true }),
  currentToken: async () => "test-customer-token",
  customerAuth: () => ({ auth: { signOut: vi.fn() } }),
}));
vi.mock("@/lib/company-context", () => ({ useCompany: () => ({ active: { name: "Crackers", greeting: "Welcome" } }) }));
vi.mock("@/lib/support-api.functions", () => ({ startConversation: vi.fn(), continueConversation: vi.fn(), getConversation: vi.fn() }));

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  // Existing JSON endpoints remain the fallback when SSE is not implemented.
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async () => new Response(null, { status: 405 })));
  Object.defineProperty(HTMLElement.prototype, "scrollTo", { configurable: true, value: vi.fn() });
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe("customer chat backend behavior", () => {
  it.each([false, true])("rejects mismatched history and recovers via the original ID (compact=%s)", async (compact) => {
    const key = conversationStoreKey("customer-a");
    localStorage.setItem(key, "original-case");
    vi.mocked(getConversation).mockResolvedValueOnce({ ok: true, data: {
      conversation_id: "wrong-case", status: "completed", messages: [{ role: "assistant", content: "Unrelated history" }],
    } }).mockResolvedValueOnce({ ok: true, data: {
      conversation_id: "original-case", status: "awaiting_input", messages: [{ role: "assistant", content: "Original history" }],
    } });
    render(<ChatPanel compact={compact} />);
    await screen.findByRole("alert");
    expect(screen.queryByText("Unrelated history")).toBeNull();
    expect(localStorage.getItem(key)).toBe("original-case");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByText("Original history");
    expect(getConversation).toHaveBeenNthCalledWith(2, { data: { token: "test-customer-token", id: "original-case" } });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled();
    expect(localStorage.getItem(key)).toBe("original-case");
  });

  it("preserves existing messages and ID when a JSON continuation fallback returns another case", async () => {
    const key = conversationStoreKey("customer-a");
    localStorage.setItem(key, "original-case");
    vi.mocked(getConversation).mockResolvedValue({ ok: true, data: {
      conversation_id: "original-case", status: "awaiting_input", messages: [{ role: "assistant", content: "Original question" }],
    } });
    vi.mocked(continueConversation).mockResolvedValue({ ok: true, data: { conversation_id: "wrong-case", status: "completed", message: "Unrelated reply" } });
    render(<ChatPanel />);
    await screen.findByText("Original question");
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "My follow-up" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByRole("alert");
    expect(screen.queryByText("Unrelated reply")).toBeNull();
    expect(screen.getByText("Original question")).toBeInTheDocument();
    expect(screen.getByText("My follow-up")).toBeInTheDocument();
    expect(localStorage.getItem(key)).toBe("original-case");
    expect(continueConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", conversation_id: "original-case", message: "My follow-up", image: null } });
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(getConversation).toHaveBeenLastCalledWith({ data: { token: "test-customer-token", id: "original-case" } });
    expect(continueConversation).toHaveBeenCalledTimes(1);
    expect(startConversation).not.toHaveBeenCalled();
  });

  it("preserves loaded history when refreshing an expired image returns a mismatched ID", async () => {
    localStorage.setItem(conversationStoreKey("customer-a"), "image-case");
    vi.mocked(getConversation).mockResolvedValueOnce({ ok: true, data: {
      conversation_id: "image-case", status: "awaiting_input", messages: [{ role: "user", content: "My screenshot", image_url: "https://storage.example/image.png" }],
    } }).mockResolvedValueOnce({ ok: true, data: {
      conversation_id: "wrong-case", status: "completed", messages: [{ role: "assistant", content: "Wrong refreshed history" }],
    } });
    render(<ChatPanel />);
    fireEvent.error(await screen.findByRole("img", { name: "Attached image" }));
    fireEvent.click(screen.getByRole("button", { name: "Reload image" }));
    await screen.findByRole("alert");
    expect(screen.getByText("My screenshot")).toBeInTheDocument();
    expect(screen.queryByText("Wrong refreshed history")).toBeNull();
    expect(localStorage.getItem(conversationStoreKey("customer-a"))).toBe("image-case");
  });

  it("renders the exact interrupt-only sequence once and keeps the composer enabled", async () => {
    const encoder = new TextEncoder();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new ReadableStream({ start(controller) {
      controller.enqueue(encoder.encode('event: input_required\ndata: {"conversation_id":"account-case","requires_input":true,"input_metadata":{"message":"Please provide your account identifier..."},"message":"Please provide your account identifier..."}\n\nevent: complete\ndata: {"conversation_id":"account-case","status":"awaiting_input","requires_input":true}\n\n'));
      controller.close();
    } }), { headers: { "content-type": "text/event-stream" } })));
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Help with my account" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Please provide your account identifier...");
    expect(screen.getAllByText("Please provide your account identifier...")).toHaveLength(1);
    expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled();
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Account A" } });
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
    expect(localStorage.getItem(conversationStoreKey("customer-a"))).toBe("account-case");
  });

  it("surfaces mismatched IDs without replacing the saved original ID", async () => {
    const encoder = new TextEncoder();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new ReadableStream({ start(controller) {
      controller.enqueue(encoder.encode('event: conversation_started\ndata: {"conversation_id":"original-case"}\n\nevent: input_required\ndata: {"conversation_id":"other-case","requires_input":true,"message":"Other customer question"}\n\n'));
      controller.close();
    } }), { headers: { "content-type": "text/event-stream" } })));
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Help" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByRole("alert");
    expect(localStorage.getItem(conversationStoreKey("customer-a"))).toBe("original-case");
    expect(screen.queryByText("Other customer question")).toBeNull();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
  });

  it("persists the streamed ID immediately and resumes the same case after two interrupts", async () => {
    let stream: ReadableStreamDefaultController<Uint8Array> | undefined;
    const encoder = new TextEncoder();
    const sendEvent = (event: string, data: unknown) => {
      if (!stream) throw new Error("Missing stream");
      stream.enqueue(encoder.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
    };
    const requests: RequestInit[] = [];
    vi.stubGlobal("fetch", vi.fn().mockImplementation(async (_url: string, init: RequestInit) => {
      requests.push(init);
      return new Response(new ReadableStream<Uint8Array>({ start(controller) { stream = controller; } }), { headers: { "content-type": "text/event-stream" } });
    }));
    render(<ChatPanel />);
    const submit = async (text: string, count: number) => {
      fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: text } });
      fireEvent.click(screen.getByRole("button", { name: "Send" }));
      await waitFor(() => expect(requests).toHaveLength(count));
    };
    await submit("Where is order A?", 1);
    sendEvent("conversation_started", { conversation_id: "stream-case" });
    sendEvent("token", { content: "Which " });
    await screen.findByText("Which", { exact: false });
    expect(localStorage.getItem(conversationStoreKey("customer-a"))).toBe("stream-case");
    sendEvent("token", { content: "order number?" });
    sendEvent("input_required", { conversation_id: "stream-case", requires_input: true, input_metadata: { field: "order" } });
    sendEvent("complete", { status: "completed", requires_input: true });
    await waitFor(() => expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled());
    expect(screen.getAllByText("Which order number?")).toHaveLength(1);
    await submit("Order A", 2);
    expect(JSON.parse(String(requests[1]?.body))).toEqual({ message: "Order A", conversation_id: "stream-case" });
    sendEvent("conversation_resumed", { conversation_id: "stream-case" });
    sendEvent("token", { content: "Which delivery date?" });
    sendEvent("input_required", { conversation_id: "stream-case", requires_input: true, input_metadata: null });
    sendEvent("complete", { status: "awaiting_input", requires_input: true });
    await waitFor(() => expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled());
    await submit("Tomorrow", 3);
    expect(JSON.parse(String(requests[2]?.body))).toEqual({ message: "Tomorrow", conversation_id: "stream-case" });
    sendEvent("token", { content: "It arrives tomorrow." });
    sendEvent("complete", { status: "completed", requires_input: false });
    await screen.findByText("It arrives tomorrow.");
    await waitFor(() => expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled());
    expect(startConversation).not.toHaveBeenCalled();
    expect(continueConversation).not.toHaveBeenCalled();
  });

  it("keeps partial output and restores after streaming errors instead of resending the POST", async () => {
    const encoder = new TextEncoder();
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(new ReadableStream({ start(controller) {
      controller.enqueue(encoder.encode('event: conversation_started\ndata: {"conversation_id":"partial-case"}\n\nevent: token\ndata: {"content":"Checking your order"}\n\nevent: error\ndata: {"message":"Try restoring your chat."}\n\n'));
      controller.close();
    } }), { headers: { "content-type": "text/event-stream" } })));
    vi.mocked(getConversation).mockResolvedValue({ ok: true, data: { conversation_id: "partial-case", status: "awaiting_input", messages: [{ role: "assistant", content: "Which order?" }] } });
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "My order" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByRole("alert");
    expect(screen.getAllByText("Checking your order")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByText("Which order?");
    expect(getConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", id: "partial-case" } });
    expect(startConversation).not.toHaveBeenCalled();
    expect(continueConversation).not.toHaveBeenCalled();
  });

  it("keeps offering input to allow subsequent requests after a completed backend turn", async () => {
    vi.mocked(startConversation).mockResolvedValue({ ok: true, data: { conversation_id: "case-a", status: "completed", requires_input: false, message: "Your order was delivered." } });
    vi.mocked(continueConversation).mockResolvedValue({ ok: true, data: { conversation_id: "case-a", status: "completed", requires_input: false, message: "Refund processed." } });
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Where is order A?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Your order was delivered.");
    await waitFor(() => expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled());
    expect(startConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", message: "Where is order A?", image: null } });
    expect(continueConversation).not.toHaveBeenCalled();
    expect(localStorage.getItem(conversationStoreKey("customer-a"))).toBe("case-a");

    // The user can now send another request in the same conversation:
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "I need a refund" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Refund processed.");
    expect(continueConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", conversation_id: "case-a", message: "I need a refund", image: null } });
  });

  it("keeps offering input to allow subsequent requests even after escalation", async () => {
    vi.mocked(startConversation).mockResolvedValue({ ok: true, data: { conversation_id: "case-esc", status: "escalated", requires_input: false, message: "Your issue has been escalated to our Technical Support Team." } });
    vi.mocked(continueConversation).mockResolvedValue({ ok: true, data: { conversation_id: "case-esc", status: "completed", requires_input: false, message: "Our hours are 9 AM to 6 PM." } });
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Please escalate to tech support" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Passed to our support team");
    await waitFor(() => expect(screen.getByPlaceholderText("Describe your issue…")).toBeEnabled());
    expect(startConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", message: "Please escalate to tech support", image: null } });

    // The user can continue chatting in the same conversation after escalation:
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "What are your support hours?" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("Our hours are 9 AM to 6 PM.");
    expect(continueConversation).toHaveBeenCalledWith({ data: { token: "test-customer-token", conversation_id: "case-esc", message: "What are your support hours?", image: null } });
  });

  it("stops offering continuation when conversation is closed", async () => {
    vi.mocked(startConversation).mockResolvedValue({ ok: true, data: { conversation_id: "case-closed", status: "closed", requires_input: false, message: "This case has been closed." } });
    render(<ChatPanel />);
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Close my ticket" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText("This conversation has ended.");
    await waitFor(() => expect(screen.queryByPlaceholderText("Describe your issue…")).toBeNull());
  });

  it("keeps the saved conversation during outages and retries restoration, not a POST", async () => {
    const key = conversationStoreKey("customer-a");
    localStorage.setItem(key, "case-b");
    vi.mocked(getConversation).mockResolvedValueOnce({ ok: false, error: "Service unavailable", status: 503 }).mockResolvedValueOnce({ ok: true, data: {
      conversation_id: "case-b", status: "awaiting_input", messages: [{ role: "user", content: "Order B" }, { role: "assistant", content: "Which delivery date?" }],
    } });
    render(<ChatPanel />);
    await screen.findByRole("alert");
    expect(localStorage.getItem(key)).toBe("case-b");
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    expect(getConversation).toHaveBeenCalledTimes(2);
    expect(startConversation).not.toHaveBeenCalled();
    expect(continueConversation).not.toHaveBeenCalled();
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Tomorrow" } });
    expect(screen.getByRole("button", { name: "Send" })).toBeEnabled();
  });

  it("does not restore another customer's previously saved conversation", () => {
    localStorage.setItem(conversationStoreKey("customer-b"), "private-case-b");
    render(<ChatPanel />);
    expect(getConversation).not.toHaveBeenCalled();
  });

  it("renders signed images returned in restored customer history", async () => {
    localStorage.setItem(conversationStoreKey("customer-a"), "case-c");
    vi.mocked(getConversation).mockResolvedValue({ ok: true, data: {
      conversation_id: "case-c", status: "awaiting_input", messages: [{ role: "user", content: "", image_url: "https://storage.example/image.png?signature=test" }],
    } });
    render(<ChatPanel />);
    const image = await screen.findByRole("img", { name: "Attached image" });
    expect(image).toHaveAttribute("src", "https://storage.example/image.png?signature=test");
    fireEvent.error(image);
    fireEvent.click(screen.getByRole("button", { name: "Reload image" }));
    await waitFor(() => expect(getConversation).toHaveBeenCalledTimes(2));
  });

  it("preserves image previews, removal, and sending text with an image", async () => {
    vi.mocked(startConversation).mockResolvedValue({ ok: true, data: { conversation_id: "image-case", status: "awaiting_input", requires_input: true, message: "Which checkout step?" } });
    const { container } = render(<ChatPanel />);
    const picker = container.querySelector('input[type="file"]');
    if (!(picker instanceof HTMLInputElement)) throw new Error("Missing image picker");
    const file = new File(["image-data"], "checkout.png", { type: "image/png" });
    fireEvent.change(picker, { target: { files: [file] } });
    await screen.findByRole("img", { name: "Image preview" });
    fireEvent.click(screen.getByRole("button", { name: "Remove image" }));
    expect(screen.queryByRole("img", { name: "Image preview" })).toBeNull();
    expect(screen.getByRole("button", { name: "Send" })).toBeDisabled();
    fireEvent.change(picker, { target: { files: [file] } });
    await screen.findByRole("img", { name: "Image preview" });
    fireEvent.change(screen.getByPlaceholderText("Describe your issue…"), { target: { value: "Checkout fails" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(startConversation).toHaveBeenCalledWith({ data: {
      token: "test-customer-token", message: "Checkout fails", image: { name: "checkout.png", type: "image/png", base64: btoa("image-data") },
    } }));
    expect(screen.queryByRole("img", { name: "Image preview" })).toBeNull();
  });

  it("continues an awaiting-input conversation with only a JPEG image", async () => {
    localStorage.setItem(conversationStoreKey("customer-a"), "image-only-case");
    vi.mocked(getConversation).mockResolvedValue({ ok: true, data: { conversation_id: "image-only-case", status: "awaiting_input", messages: [] } });
    vi.mocked(continueConversation).mockResolvedValue({ ok: true, data: { conversation_id: "image-only-case", status: "awaiting_input", requires_input: true, message: "Which error?" } });
    const { container } = render(<ChatPanel />);
    await waitFor(() => expect(screen.getByRole("button", { name: "Attach image" })).toBeEnabled());
    const picker = container.querySelector('input[type="file"]');
    if (!(picker instanceof HTMLInputElement)) throw new Error("Missing image picker");
    fireEvent.change(picker, { target: { files: [new File(["jpeg-data"], "error.jpeg", { type: "image/jpeg" })] } });
    await screen.findByRole("img", { name: "Image preview" });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await waitFor(() => expect(continueConversation).toHaveBeenCalledWith({ data: {
      token: "test-customer-token", conversation_id: "image-only-case", message: "", image: { name: "error.jpeg", type: "image/jpeg", base64: btoa("jpeg-data") },
    } }));
    expect(startConversation).not.toHaveBeenCalled();
  });
});