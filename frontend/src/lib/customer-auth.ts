import { createClient, type Session } from "@supabase/supabase-js";
import { useEffect, useState } from "react";

// Customers sign in to the auth project configured via environment variables.
// Configurable per environment via VITE_CUSTOMER_SUPABASE_* (set in .env.local).
const URL = import.meta.env["VITE_CUSTOMER_SUPABASE_URL"]?.trim() || "";
const KEY = import.meta.env["VITE_CUSTOMER_SUPABASE_ANON_KEY"]?.trim() || "";

let client: ReturnType<typeof createClient> | null = null;
export function customerAuth() {
  if (!client) {
    if (!URL || !KEY) {
      console.warn(
        "Supabase credentials missing. Set VITE_CUSTOMER_SUPABASE_URL and VITE_CUSTOMER_SUPABASE_ANON_KEY in frontend/.env.local"
      );
      client = createClient("http://127.0.0.1:54321", "dummy-anon-key", {
        auth: { persistSession: false, autoRefreshToken: false },
      });
    } else {
      client = createClient(URL, KEY, { auth: { persistSession: true, autoRefreshToken: true } });
    }
  }
  return client;
}

export async function currentToken(): Promise<string> {
  const { data, error } = await customerAuth().auth.getSession();
  if (error) throw new Error("Your session couldn't be checked. Please sign in again.");
  if (!data.session?.access_token) throw new Error("Please sign in to chat with support.");
  return data.session.access_token;
}

export function useCustomerSession() {
  const [session, setSession] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const auth = customerAuth().auth;
    auth.getSession().then(({ data }) => { setSession(data.session); setReady(true); });
    const { data } = auth.onAuthStateChange((_e, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);
  return { session, ready };
}
