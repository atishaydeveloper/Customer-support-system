import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { companies as seed, type Company } from "./mock-data";
import { fetchCompanies, updateCompanyDetails, createCompany as apiCreateCompany } from "./admin-api";

interface Ctx {
  companies: Company[];
  active: Company;
  setActiveId: (id: string) => void;
  updateActive: (patch: Partial<Company>) => Promise<void>;
  registerCompany: (data: {
    id: string;
    name: string;
    domain?: string;
    supportEmail?: string;
    tagline?: string;
    greeting?: string;
    index?: string;
  }) => Promise<Company>;
  reloadCompanies: () => Promise<void>;
}
const CompanyCtx = createContext<Ctx | null>(null);

export function CompanyProvider({ children }: { children: ReactNode }) {
  const [list, setList] = useState<Company[]>(seed);
  const [activeId, setActiveId] = useState(seed[0]!.id);

  const reloadCompanies = async () => {
    try {
      const live = await fetchCompanies();
      if (live && live.length > 0) {
        setList(live);
        setActiveId((prev) => (live.some((c) => c.id === prev) ? prev : live[0]!.id));
      }
    } catch {
      // Fallback to initial seed if backend is unreachable
    }
  };

  useEffect(() => {
    void reloadCompanies();
  }, []);

  const active = list.find((c) => c.id === activeId) ?? list[0] ?? seed[0]!;

  const updateActive = async (patch: Partial<Company>) => {
    setList((l) => l.map((c) => (c.id === activeId ? { ...c, ...patch } : c)));
    try {
      await updateCompanyDetails(activeId, patch);
    } catch (e) {
      console.error("Failed to persist company update to backend:", e);
    }
  };

  const registerCompany = async (data: {
    id: string;
    name: string;
    domain?: string;
    supportEmail?: string;
    tagline?: string;
    greeting?: string;
    index?: string;
  }): Promise<Company> => {
    const created = await apiCreateCompany(data);
    setList((prev) => [...prev.filter((c) => c.id !== created.id), created]);
    setActiveId(created.id);
    return created;
  };

  return (
    <CompanyCtx.Provider value={{ companies: list, active, setActiveId, updateActive, registerCompany, reloadCompanies }}>
      {children}
    </CompanyCtx.Provider>
  );
}

export function useCompany() {
  const v = useContext(CompanyCtx);
  if (!v) throw new Error("useCompany must be inside CompanyProvider");
  return v;
}
