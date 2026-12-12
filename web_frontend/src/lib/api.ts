/**
 * SINGLE POINT OF API ACCESS.
 *
 * Every request the app makes goes through one of the two functions below (plain `fetch`, no axios):
 *   - public_api_call   no token (login, register, reference data)
 *   - private_api_call  adds `Authorization: Bearer <token>`; on 401 the session is cleared and the app is told to
 *                       go back to the login page.
 * Both share one `request()` so base URL, JSON handling, error shape and timeouts live in exactly one place.
 * Feature code should call the typed wrappers in `endpoints.ts`, which in turn only use these two functions.
 */
import { clearToken, getToken, UNAUTHORIZED_EVENT } from "./token";

export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost").replace(/\/+$/, "");
const TIMEOUT_MS = 60_000; // irrigation advice replays weather day by day and can take a while

export type QueryValue = string | number | boolean | null | undefined;

export interface CallOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  /** JSON body (objects are serialised). */
  body?: unknown;
  query?: Record<string, QueryValue>;
  signal?: AbortSignal;
  headers?: Record<string, string>;
  /** Read a successful response as a file (audio) instead of JSON. */
  blob?: boolean;
}

/** The backend's error `detail` is either a string or a list of validation problems. */
export class ApiError extends Error {
  readonly status: number; // 0 = network error / timeout
  readonly detail: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }

  get isNetwork() {
    return this.status === 0;
  }
}

/** Joins the base and the path as strings: the base may be a full URL (`http://localhost:8000`) or a path behind the
 * same host's reverse proxy (`/api` in Docker). `new URL(path, base)` cannot do both: it rejects a relative base and
 * drops the base's own path when `path` starts with "/". */
function buildUrl(path: string, query?: CallOptions["query"]): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost";
  const base = /^https?:\/\//i.test(API_BASE_URL) ? API_BASE_URL : `${origin}${API_BASE_URL}`;
  const url = new URL(`${base}${p}`);

  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
    }
  }
  
  return url.toString();
}

function messageFromDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    // FastAPI/pydantic: [{loc: ["body","phone"], msg: "..."}]
    return detail
      .map((d) => {
        if (d && typeof d === "object" && "msg" in d) {
          const loc = Array.isArray((d as { loc?: unknown[] }).loc) ? (d as { loc: unknown[] }).loc.filter((p) => p !== "body").join(".") : "";
          return loc ? `${loc}: ${(d as { msg: string }).msg}` : (d as { msg: string }).msg;
        }
        return String(d);
      })
      .join("; ");
  }
  return fallback;
}

async function request<T>(path: string, opts: CallOptions, authenticated: boolean): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json", ...opts.headers };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (authenticated) {
    const token = getToken();
    if (!token) {
      notifyUnauthorized();
      throw new ApiError("Not signed in", 401);
    }
    headers.Authorization = `Bearer ${token}`;
  }

  const timeout = new AbortController();
  const timer = setTimeout(() => timeout.abort(), TIMEOUT_MS);
  const onAbort = () => timeout.abort();
  opts.signal?.addEventListener("abort", onAbort);

  let res: Response;
  try {
    res = await fetch(buildUrl(path, opts.query), {
      method: opts.method ?? (opts.body !== undefined ? "POST" : "GET"),
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: timeout.signal,
      cache: "no-store",
    });
  } catch (e) {
    if (opts.signal?.aborted) throw e; // caller cancelled: let it through untouched
    throw new ApiError(e instanceof DOMException && e.name === "AbortError" ? "Request timed out" : "Cannot reach the server", 0, e);
  } finally {
    clearTimeout(timer);
    opts.signal?.removeEventListener("abort", onAbort);
  }

  if (res.status === 204) return undefined as T;

  if (res.ok && opts.blob) return (await res.blob()) as T;

  let payload: unknown = null;
  const text = await res.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = text;
    }
  }

  if (!res.ok) {
    const detail = payload && typeof payload === "object" && "detail" in payload ? (payload as { detail: unknown }).detail : payload;
    if (res.status === 401 && authenticated) notifyUnauthorized();
    throw new ApiError(messageFromDetail(detail, `Request failed (${res.status})`), res.status, detail);
  }
  return payload as T;
}

function notifyUnauthorized() {
  clearToken();
  if (typeof window !== "undefined") window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
}

/** No token. Use for login, register and reference data. */
export function public_api_call<T = unknown>(path: string, opts: CallOptions = {}): Promise<T> {
  return request<T>(path, opts, false);
}

/** Sends the Bearer token. Use for everything that belongs to the signed-in farmer. */
export function private_api_call<T = unknown>(path: string, opts: CallOptions = {}): Promise<T> {
  return request<T>(path, opts, true);
}
