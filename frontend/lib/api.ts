/** Typed client for the live FastAPI service. No mock-data fallback is used. */
export interface Video {
  id: number | null
  title: string
  description: string | null
  original_url: string
  thumbnail_url: string | null
  creator_name: string | null
  source_platform: string | null
  category: string | null
  tags?: string[]
  published_at?: string | null
  verified_view_count: number | null
  verified_like_count?: number | null
  verified_comment_count?: number | null
  viral_score: number | null
  ranking_position: number | null
  verification_confidence: number
  trending_rank: number | null
  status?: string
  source_metadata?: Record<string, unknown>
}
export interface AIInsight {
  id: number
  title: string
  content: string
  confidence: number
  insight_type?: string
  created_at?: string
  related_videos?: number[]
}
export interface DiscoveryResponse {
  videos: Video[]
  count: number
  query?: string | null
  generated_at?: string
  cache_status?: "database" | "redis" | "live" | "refreshed"
  last_fetched_at?: string | null
  persistence?: { enabled: boolean; success: boolean; saved_count: number; error?: string | null }
  source_results: Record<string, {success: boolean; count: number; error?: string | null}>
}
export interface ProviderStatus {
  provider_name: string
  display_name: string
  is_active: boolean
  configured?: boolean
  api_credentials_configured?: boolean
  connection_state?: string
  required_configuration?: string | null
  error_count: number
  target_count?: number
  excluded_own_page_count?: number
  discovery_scope?: string
  video_discovery_method?: string
  reels_discovery_supported?: boolean
  limitation?: string
  last_error_code?: number | null
  last_error_type?: string | null
  last_error_message?: string | null
  discovery_method?: string
  requires_page_ids?: boolean
  requires_facebook_access_token?: boolean
  coverage_limitation?: string
  source_type?: string
  global_discovery_available?: boolean
}

const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, '')

// Shared in-memory GET cache survives Next.js client-side route/tab navigation.
// Concurrent callers for the same endpoint share one network request.
const GET_CACHE_TTL_MS = 60_000
const getCache = new Map<string, { expiresAt: number; value: unknown }>()
const inFlightGets = new Map<string, Promise<unknown>>()

async function request<T>(
  endpoint: string,
  options: RequestInit = {},
  forceRefresh = false,
  skipMemoryCache = false,
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase()
  const cacheKey = `${method}:${endpoint}`
  const canCache = method === 'GET' && !skipMemoryCache

  if (canCache && forceRefresh) {
    getCache.delete(cacheKey)
    inFlightGets.delete(cacheKey)
  }

  if (canCache && !forceRefresh) {
    const cached = getCache.get(cacheKey)
    if (cached && cached.expiresAt > Date.now()) return cached.value as T
    if (cached) getCache.delete(cacheKey)

    const pending = inFlightGets.get(cacheKey)
    if (pending) return pending as Promise<T>
  }

  const fetchPromise = (async () => {
    const controller = new AbortController()
    const timeoutId = setTimeout(() => controller.abort(), 20_000)
    let response: Response
    try {
      response = await fetch(`${API_URL}${endpoint}`, {
        ...options,
        signal: options.signal || controller.signal,
        headers: {'Accept': 'application/json', ...(options.headers || {})},
        // The application-level cache above is intentional; bypass browser/CDN
        // caching so an explicit Refresh always reaches the API.
        cache: 'no-store',
      })
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new Error('Request timed out after 20 seconds. Partial provider failures are reported by the API; please retry.')
      }
      throw error
    } finally {
      clearTimeout(timeoutId)
    }
    if (!response.ok) {
      const body = await response.text().catch(() => '')
      throw new Error(`API ${response.status}: ${body || response.statusText}`)
    }
    const value = await response.json() as T
    if (canCache) getCache.set(cacheKey, { value, expiresAt: Date.now() + GET_CACHE_TTL_MS })
    return value
  })()

  if (canCache) inFlightGets.set(cacheKey, fetchPromise)
  try {
    return await fetchPromise
  } finally {
    if (canCache && inFlightGets.get(cacheKey) === fetchPromise) {
      inFlightGets.delete(cacheKey)
    }
  }
}

export const api = {
  health: () => request<Record<string, unknown>>('/api/v1/health'),
  discover: (limit = 30, category?: string) => request<DiscoveryResponse>(`/api/v1/discover?limit=${limit}${category ? `&category=${encodeURIComponent(category)}` : ''}`),
  // PostgreSQL is the durable cache for the discovery feed. Do not trust a
  // browser-process TTL cache here: route changes must always re-read the
  // persisted feed so refreshed Reels remain present after navigation/reload.
  getTrending: (limit = 50, forceRefresh = false) => {
    const endpoint = `/api/v1/trending?limit=${limit}${forceRefresh ? '&refresh=true' : ''}`
    return request<DiscoveryResponse>(endpoint, {}, forceRefresh, true)
  },
  clearCache: (endpoint?: string) => {
    if (endpoint) {
      for (const key of getCache.keys()) if (key.endsWith(`:${endpoint}`)) getCache.delete(key)
      for (const key of inFlightGets.keys()) if (key.endsWith(`:${endpoint}`)) inFlightGets.delete(key)
      return
    }
    getCache.clear()
    inFlightGets.clear()
  },
  search: (query: string, limit = 30) => request<DiscoveryResponse>(`/api/v1/search?q=${encodeURIComponent(query)}&limit=${limit}`),
  getVideo: (id: number) => request<Video>(`/api/v1/videos/${id}`),
  getCategories: () => request<string[]>('/api/v1/categories'),
  getInsights: () => request<AIInsight[]>('/api/v1/insights'),
  getSources: () => request<Record<string, ProviderStatus>>('/api/v1/providers/status'),
  testProvider: (provider: string) => request<DiscoveryResponse>(
    `/api/v1/discover?providers=${encodeURIComponent(provider)}&limit=30&refresh=true`, {}, true
  ),
  runWorkflow: (keywords?: string[]) => request<{success: boolean; message: string; data: {videos: Video[]; count: number; insights: string[]}; errors: string[]}>('/api/v1/workflow/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({keywords, discovery_limit: 30})}),
}
