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
  source_results: Record<string, {success: boolean; count: number; error?: string | null}>
}
export interface ProviderStatus {
  provider_name: string
  display_name: string
  is_active: boolean
  configured?: boolean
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
}

const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, '')

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {'Accept': 'application/json', ...(options.headers || {})},
    cache: 'no-store',
  })
  if (!response.ok) {
    const body = await response.text().catch(() => '')
    throw new Error(`API ${response.status}: ${body || response.statusText}`)
  }
  return response.json() as Promise<T>
}

export const api = {
  health: () => request<Record<string, unknown>>('/api/v1/health'),
  discover: (limit = 30, category?: string) => request<DiscoveryResponse>(`/api/v1/discover?limit=${limit}${category ? `&category=${encodeURIComponent(category)}` : ''}`),
  getTrending: (limit = 30) => request<DiscoveryResponse>(`/api/v1/trending?limit=${limit}`),
  search: (query: string, limit = 30) => request<DiscoveryResponse>(`/api/v1/search?q=${encodeURIComponent(query)}&limit=${limit}`),
  getVideo: (id: number) => request<Video>(`/api/v1/videos/${id}`),
  getCategories: () => request<string[]>('/api/v1/categories'),
  getInsights: () => request<AIInsight[]>('/api/v1/insights'),
  getSources: () => request<Record<string, ProviderStatus>>('/api/v1/providers/status'),
  testProvider: (provider: string) => request<DiscoveryResponse>(`/api/v1/discover?providers=${encodeURIComponent(provider)}&limit=3`),
  runWorkflow: (keywords?: string[]) => request<{success: boolean; message: string; data: {videos: Video[]; count: number; insights: string[]}; errors: string[]}>('/api/v1/workflow/run', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({keywords, discovery_limit: 30})}),
}
