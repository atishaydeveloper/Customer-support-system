import { createContext, useContext, useState, type ReactNode } from "react";
import { companies as seed, type Company } from "./mock-data";

interface Ctx {
  companies: Company[];
  active: Company;
  setActiveId: (id: string) => void;
  updateActive: (patch: Partial<Company>) => void;
}
const CompanyCtx = createContext<Ctx | null>(null);

export function CompanyProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState(seed);
  const [activeId, setActiveId] = useState(seed[0]!.id);
  const active = list.find((c) => c.id === activeId) ?? list[0]!;
  const updateActive = (patch: Partial<Company>) =>
    setList((l) => l.map((c) => (c.id === activeId ? { ...c, ...patch } : c)));
  return (
    <CompanyCtx.Provider value={{ companies: list, active, setActiveId, updateActive }}>
      {children}
    </CompanyCtx.Provider>
  );
}

export function useCompany() {
  const v = useContext(CompanyCtx);
  if (!v) throw new Error("useCompany must be inside CompanyProvider");
  return v;
}
