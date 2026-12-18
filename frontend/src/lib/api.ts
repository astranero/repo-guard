/** Read the per-session cryptographic auth token injected by dashboard_server.py. */
export function getSessionToken(): string {
  const meta = document.querySelector('meta[name="rg-auth-token"]')
  return meta?.getAttribute('content')?.trim() || ''
}

/** Build JSON + X-RG-Token headers for mutating workbench POST requests. */
export function authJsonHeaders(): Record<string, string> {
  const token = getSessionToken()
  return token
    ? { 'Content-Type': 'application/json', 'X-RG-Token': token }
    : { 'Content-Type': 'application/json' }
}
