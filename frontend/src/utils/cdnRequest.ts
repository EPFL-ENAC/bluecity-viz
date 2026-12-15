/**
 * How a MapLibre map reaches the EPFL CDN.
 *
 * Every file under /bluecity/ needs the API key on the query string, or the
 * CDN answers 404. A map asks for two different things and both have to carry
 * it:
 *
 * - the tiles of a pmtiles source, `pmtiles://https://…/x.pmtiles/{z}/{x}/{y}`
 * - the archive itself, when MapLibre opens the source. That request is not a
 *   Tile, and the key has to be on it: the pmtiles protocol keeps the query
 *   string of the source url on every range request it then makes for the
 *   header and the directories. Without it the archive never opens and the
 *   only sign is a 404 from FetchSource in the console.
 *
 * In dev `baseUrl` is `/geodata`, the files are read from the checkout and no
 * key is needed, so this only ever fires in production.
 *
 * A map also asks our own backend for one layer (the habitat density). That
 * request has the same key, in a header.
 */
import type { RequestParameters, ResourceType } from 'maplibre-gl'

/**
 * The url of a CDN file, with the key on it.
 *
 * The CDN reads the key in an X-Api-Key header too, but not from a browser:
 * the browser first sends an OPTIONS with no key, and the CDN refuses it. So
 * the key has to be in the url until the CDN answers OPTIONS. Then this file
 * is the only one to change.
 *
 * The nginx of the CDN compares the raw text of the url, it does not decode it.
 * So the signs of a base64 key (`=`, `/`, `+`) must stay as they are. They are
 * allowed in a query string.
 */
export function cdnUrl(url: string, key: string | null): string {
  const escaped = encodeURIComponent(key ?? '').replace(/%(3D|2F|2B)/g, decodeURIComponent)
  return `${url}?apikey=${escaped}`
}

/** Our own backend, so the key never goes in a header to another host. */
function isBackend(url: string): boolean {
  const { origin, pathname } = new URL(url, window.location.href)
  return origin === window.location.origin && pathname.startsWith('/api/v1/')
}

/** The key is read on every request: the map outlives the dialog that sets it. */
export function cdnRequest(
  apiKey: () => string | null
): (url: string, resourceType?: ResourceType) => RequestParameters {
  return (url: string, resourceType?: ResourceType): RequestParameters => {
    const tile = resourceType === 'Tile' && url.includes('pmtiles://')
    if (tile || url.includes('/bluecity/')) {
      return { url: cdnUrl(url, apiKey()), credentials: 'include' }
    }
    const key = apiKey()
    if (key && isBackend(url)) return { url, headers: { 'X-API-Key': key } }
    return { url }
  }
}
