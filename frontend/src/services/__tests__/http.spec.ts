import { solveCVRP, type CVRPRequest } from '@/services/cvrp'
import { apiFetch } from '@/services/http'
import { fetchAreaLimits, recalculateRoutes } from '@/services/trafficAnalysis'
import { useApiKeyStore } from '@/stores/apiKey'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const fetchMock = vi.fn()

/** The headers and the url of the last call. */
function lastCall(): { url: string; headers: Headers } {
  const [url, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit | undefined]
  return { url, headers: new Headers(init?.headers) }
}

beforeEach(() => {
  localStorage.clear()
  setActivePinia(createPinia())
  fetchMock.mockReset()
  fetchMock.mockResolvedValue({ ok: true, status: 200, json: async () => ({}) })
  vi.stubGlobal('fetch', fetchMock)
})

describe('apiFetch', () => {
  it('sends the key in a header, never in the url', async () => {
    useApiKeyStore().setApiKey('KEY')
    await apiFetch('/api/v1/routes/graph-info')
    expect(lastCall().headers.get('X-API-Key')).toBe('KEY')
    expect(lastCall().url).toBe('/api/v1/routes/graph-info')
  })

  it('sends no header without a key', async () => {
    await apiFetch('/api/v1/routes/graph-info')
    expect(lastCall().headers.has('X-API-Key')).toBe(false)
  })

  it('keeps the headers of the caller', async () => {
    useApiKeyStore().setApiKey('KEY')
    await recalculateRoutes([])
    expect(lastCall().headers.get('Content-Type')).toBe('application/json')
    expect(lastCall().headers.get('X-API-Key')).toBe('KEY')
  })

  it('is what the areas and the waste tool use too', async () => {
    useApiKeyStore().setApiKey('KEY')
    await fetchAreaLimits()
    expect(lastCall().headers.get('X-API-Key')).toBe('KEY')
    await solveCVRP({} as CVRPRequest)
    expect(lastCall().headers.get('X-API-Key')).toBe('KEY')
  })
})

it('shows the message of a rate limit on the waste tool', async () => {
  fetchMock.mockResolvedValue({
    ok: false,
    status: 429,
    statusText: 'Too Many Requests',
    json: async () => ({
      detail: { code: 'rate_limited', message: 'Too many requests. Try again in 12 s.' }
    })
  })
  await expect(solveCVRP({} as CVRPRequest)).rejects.toThrow('Try again in 12 s.')
})
