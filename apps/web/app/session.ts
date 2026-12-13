"use client";

import { UserManager, WebStorageStateStore } from "oidc-client-ts";

const authority = process.env.NEXT_PUBLIC_OIDC_AUTHORITY;
const clientId = process.env.NEXT_PUBLIC_OIDC_CLIENT_ID;
export const configured = Boolean(authority && clientId);
let manager: UserManager | undefined;
export function auth() {
  if (!authority || !clientId) throw new Error("Sign-in is not configured.");
  if (!manager) {
    const store = new WebStorageStateStore({ store: window.sessionStorage });
    manager = new UserManager({
      authority, client_id: clientId, redirect_uri: window.location.origin + "/",
      response_type: "code", scope: process.env.NEXT_PUBLIC_OIDC_SCOPE || "openid profile",
      userStore: store, stateStore: store, automaticSilentRenew: false, monitorSession: false,
    });
  }
  return manager;
}

let bootstrap: Promise<boolean> | undefined;
export function loadSession() {
  if (!configured) return Promise.resolve(false);
  return bootstrap ??= (async () => {
    const query = new URLSearchParams(window.location.search);
    if (query.has("state") && (query.has("code") || query.has("error"))) {
      try {
        await auth().signinRedirectCallback();
      } finally {
        window.history.replaceState(null, "", "/");
      }
    }
    const user = await auth().getUser();
    return Boolean(user && !user.expired);
  })();
}

export async function api(path: string, init?: RequestInit, raw = false) {
  const user = await auth().getUser();
  if (!user || user.expired) throw new Error("Your session has expired. Sign out and sign in again.");
  const base = process.env.NEXT_PUBLIC_API_BASE_URL ?? window.location.origin;
  const endpoint = new URL("/api" + path, base);
  if (endpoint.protocol !== "https:" && !["localhost", "127.0.0.1"].includes(endpoint.hostname)) {
    throw new Error("The Studio API needs an HTTPS connection.");
  }
  const headers = new Headers(init?.headers);
  headers.set("Authorization", "Bearer " + user.access_token);
  const response = await fetch(endpoint, { ...init, headers, cache: "no-store", redirect: "error" });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail :
      response.status === 422 ? "Check the input lengths, references and total shot runtime." :
      "Studio request failed (" + response.status + ").");
  }
  return raw ? response.blob() : response.json();
}

export const json = (method: string, body: unknown): RequestInit => ({
  method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});
