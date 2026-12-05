import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearAdminSession,
  getAdminSession,
  getAdminToken,
  setAdminSession,
} from "@/lib/admin-auth";
import { adminLogin, adminLogout, adminRegister, fetchAdminMe } from "@/lib/admin-api";

describe("Isolated Admin Authentication", () => {
  beforeEach(() => {
    clearAdminSession();
    window.localStorage.clear();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("stores admin sessions separately from customer localStorage keys", () => {
    window.localStorage.setItem("sb-customer-auth-token", JSON.stringify({ access_token: "cust-jwt" }));
    expect(getAdminSession()).toBeNull();
    expect(getAdminToken()).toBeNull();

    setAdminSession({
      token: "relay_admin_v1.payload.sig",
      admin: {
        id: "adm-1",
        email: "ops@acme.com",
        full_name: "Ops Lead",
        company_id: "acme",
        role: "company_admin",
      },
    });

    expect(getAdminToken()).toBe("relay_admin_v1.payload.sig");
    expect(getAdminSession()?.admin.company_id).toBe("acme");

    clearAdminSession();
    expect(getAdminToken()).toBeNull();
    expect(window.localStorage.getItem("sb-customer-auth-token")).toContain("cust-jwt");
  });

  it("logs in with Company ID + credentials and never sends customer tokens to /api/admin/*", async () => {
    window.localStorage.setItem("sb-customer-auth-token", JSON.stringify({ access_token: "cust-jwt" }));

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({
          token: "relay_admin_v1.acme.sig",
          admin: {
            id: "adm-acme",
            email: "admin@acme.com",
            full_name: "Acme Admin",
            company_id: "acme",
            role: "company_admin",
          },
        })
      )
      .mockResolvedValueOnce(
        Response.json({
          user_id: "adm-acme",
          email: "admin@acme.com",
          company_id: "acme",
          is_admin: true,
          is_superadmin: false,
          allowed_companies: ["acme"],
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    const session = await adminLogin("acme", "admin@acme.com", "strongpass123");
    expect(session.admin.company_id).toBe("acme");
    expect(getAdminToken()).toBe("relay_admin_v1.acme.sig");

    const me = await fetchAdminMe();
    expect(me.allowed_companies).toEqual(["acme"]);
    const secondCallInit = fetchMock.mock.calls[1]?.[1] as RequestInit;
    const authHeader = (secondCallInit?.headers as Record<string, string>)["Authorization"];
    expect(authHeader).toBe("Bearer relay_admin_v1.acme.sig");

    adminLogout();
    expect(getAdminToken()).toBeNull();
  });

  it("registers a new company admin and stores the returned admin token", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(
      Response.json(
        {
          token: "relay_admin_v1.newco.sig",
          admin: {
            id: "adm-newco",
            email: "founder@newco.io",
            full_name: "Founder",
            company_id: "newco",
            role: "company_admin",
          },
          company: {
            id: "newco",
            name: "NewCo",
            domain: "newco.io",
            support_email: "support@newco.io",
            index: "crackers-customer-support-v2",
          },
        },
        { status: 201 }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const res = await adminRegister({
      companyId: "newco",
      companyName: "NewCo",
      email: "founder@newco.io",
      password: "supersecurepassword",
      fullName: "Founder",
    });

    expect(res.company?.id).toBe("newco");
    expect(getAdminToken()).toBe("relay_admin_v1.newco.sig");
  });
});
