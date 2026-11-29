import { useState } from "react";
import { MessageCircle, X } from "lucide-react";
import { useCompany } from "@/lib/company-context";
import { ChatPanel } from "./ChatPanel";

export function ChatBubble() {
  const [open, setOpen] = useState(false);
  const { active } = useCompany();
  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col items-end gap-3">
      {open && (
        <div className="flex h-[560px] w-[min(380px,calc(100vw-2.5rem))] animate-rise flex-col overflow-hidden rounded-2xl border bg-card shadow-lift">
          <div className="flex items-center gap-3 bg-ink px-4 py-3 text-ink-foreground">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-accent font-display font-semibold text-accent-foreground">{active.name[0]}</div>
            <div className="leading-tight">
              <p className="text-sm font-semibold">{active.name} Support</p>
              <p className="text-xs opacity-70">Usually replies instantly</p>
            </div>
            <button onClick={() => setOpen(false)} className="ml-auto opacity-70 hover:opacity-100" aria-label="Close chat"><X className="h-4 w-4" /></button>
          </div>
          <div className="min-h-0 flex-1"><ChatPanel compact /></div>
        </div>
      )}
      <button onClick={() => setOpen((o) => !o)} aria-label="Open support chat"
        className="flex h-14 w-14 items-center justify-center rounded-full bg-ink text-ink-foreground shadow-lift transition hover:scale-105">
        {open ? <X className="h-5 w-5" /> : <MessageCircle className="h-6 w-6" />}
      </button>
    </div>
  );
}
