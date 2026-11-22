import { createClient, type Session } from "@supabase/supabase-js";
import { useEffect, useState } from "react";

// Customers sign in to the same auth project the Crackers backend validates against.
// URL and publishable key are public values, configurable per environment
// (local dev, Docker, preview) via VITE_CUSTOMER_SUPABASE_* — no code changes needed.
const URL = import.meta.env["VITE_CUSTOMER_SUPABASE_URL"]?.trim() || "https://eepnmsfbcrzeccnbuljn.supabase.co";
const KEY = import.meta.env["VITE_CUSTOMER_SUPABASE_ANON_KEY"]?.trim() || "sb_publishable_dOkUjVv9K7W-qOY7b1FWaQ_qgBEJdcB";

let client: ReturnType<typeof createClient> | null = null;
export function customerAuth() {
  if (!client) client = createClient(URL, KEY, { auth: { persistSession: true, autoRefreshToken: true } });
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
