import { useState } from "react";
import { RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";

export function ChatImage({ src, refresh, disabled }: { src: string; refresh?: () => void; disabled: boolean }) {
  const [failed, setFailed] = useState(false);
  if (failed) return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span>Image unavailable</span>
      {refresh && <Button type="button" variant="outline" size="sm" onClick={refresh} disabled={disabled}>
        <RefreshCw className="h-3.5 w-3.5" /> Reload image
      </Button>}
    </div>
  );
  return <img src={src} alt="Attached image" className="max-h-48 max-w-full rounded-lg" onError={() => setFailed(true)} />;
}