import { useEffect, useState } from "react";

export interface AdminAccount {
  id: string;
  email: string;
  full_name?: string | null;
  company_id: string;
  role: string;
}

export interface AdminSession {
  token: string;
  admin: AdminAccount;
}

const ADMIN_SESSION_STORAGE_KEY = "relay.admin.session.v1";
const ADMIN_AUTH_CHANGE_EVENT = "relay-admin-auth-change";

export function getAdminSession(): AdminSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(ADMIN_SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AdminSession;
    if (!parsed || typeof parsed.token !== "string" || !parsed.token) {
      return null;
    }
    return parsed;
  } catch {
    return null;
  }
}

export function getAdminToken(): string | null {
  return getAdminSession()?.token ?? null;
}

export function setAdminSession(session: AdminSession): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(ADMIN_SESSION_STORAGE_KEY, JSON.stringify(session));
    window.dispatchEvent(new Event(ADMIN_AUTH_CHANGE_EVENT));
  } catch {
    // Ignore storage quota errors
  }
}

export function clearAdminSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(ADMIN_SESSION_STORAGE_KEY);
    window.dispatchEvent(new Event(ADMIN_AUTH_CHANGE_EVENT));
  } catch {
    // Ignore storage errors
  }
}

export function useAdminSession() {
  const [session, setSession] = useState<AdminSession | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const sync = () => {
      setSession(getAdminSession());
      setReady(true);
    };
    sync();

    const onStorage = (e: StorageEvent) => {
      if (!e.key || e.key === ADMIN_SESSION_STORAGE_KEY) {
        sync();
      }
    };
    window.addEventListener(ADMIN_AUTH_CHANGE_EVENT, sync);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(ADMIN_AUTH_CHANGE_EVENT, sync);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return { session, ready };
}
