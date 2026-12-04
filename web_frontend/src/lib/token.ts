/** Access-token storage (browser only). Every access is guarded: storage can be blocked or empty. */
const KEY = "brihi.token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string): void {
  try {
    window.localStorage.setItem(KEY, token);
  } catch {
    /* storage blocked: the session will last until reload only */
  }
}

export function clearToken(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    /* nothing to clear */
  }
}

export const UNAUTHORIZED_EVENT = "brihi:unauthorized";
