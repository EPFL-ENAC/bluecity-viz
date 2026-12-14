import { useApiKeyStore } from '@/stores/apiKey'

/**
 * Every call to our backend goes through here, so the key is on all of them.
 * It goes in a header and never in the URL: URLs end up in the server logs.
 * The backend key is the same one as the CDN key.
 */
export function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const { apiKey } = useApiKeyStore()
  if (!apiKey) return fetch(url, init)
  const headers = new Headers(init.headers)
  headers.set('X-API-Key', apiKey)
  return fetch(url, { ...init, headers })
}
