// "Sign in with Microsoft" — browser side of the azure_ad template (backend/azure_ad).
// Talks only to your API; Microsoft credentials and tokens never reach the browser.

const API = (process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/$/, '');
const PREFIX = '/auth/azure';

export type AzureCallbackParams = { ticket?: string; next?: string; error?: string; message?: string };

/** Full-page navigation target: the API redirects on to Microsoft. `next` must be a relative path. */
export function azureLoginUrl(next?: string): string {
  const q = next && next.startsWith('/') ? `?next=${encodeURIComponent(next)}` : '';
  return `${API}${PREFIX}/login${q}`;
}

/** True when the API has Microsoft sign-in configured (all AZURE_AD_* values set). */
export async function azureEnabled(): Promise<boolean> {
  try {
    const res = await fetch(`${API}${PREFIX}/status`, { cache: 'no-store' });
    return res.ok && (await res.json())?.enabled === true;
  } catch {
    return false;
  }
}

/** Reads #ticket / #error from the callback URL, then removes it from the address bar and history. */
export function readCallbackParams(): AzureCallbackParams {
  if (typeof window === 'undefined') return {};
  const p = new URLSearchParams(window.location.hash.replace(/^#/, ''));
  window.history.replaceState(null, '', window.location.pathname + window.location.search);
  const get = (k: string) => p.get(k) || undefined;
  return { ticket: get('ticket'), next: get('next'), error: get('error'), message: get('message') };
}

/** Swaps the one-time ticket for your app's login response (whatever the backend's login_response returns). */
export async function exchangeTicket<T = any>(ticket: string): Promise<T> {
  const res = await fetch(`${API}${PREFIX}/exchange`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticket }),
  });
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : 'Sign-in failed. Please try again.');
  return body as T;
}
