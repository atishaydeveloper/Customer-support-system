import type { ReactNode } from "react";
export function PageHeader({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
      <div><p className="eyebrow mb-2">{eyebrow}</p><h1 className="text-4xl">{title}</h1></div>
      {children}
    </div>
  );
}
