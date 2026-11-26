/** API client for the Viral Video Discovery Platform */

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

interface Video {
  id: number | null
  title: string
  description: string | null
  original_url: string
  thumbnail_url: string | null
  creator_name: string | null
  source_platform: string | null
  category: string | null
  verified_view_count: number | null
  viral_score: number | null
  ranking_position: number | null
  verification_confidence: number
  trending_rank: number | null
}

interface AIInsight {
  id: number
  title: string
  content: string
  confidence: number
}

interface Category {
  id: number
  name: string
}

interface HealthResponse {
  status: string
  timestamp: string
  database: string
  cache: string
}

class APIClient {
  private baseUrl: string

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options.headers,
      },
      ...options,
    })

    if (!response.ok) {
      throw new Error(`API error: ${response.status} ${response.statusText}`)
    }

    return response.json()
  }

  // Health check
  async health(): Promise<HealthResponse> {
    return this.request('/api/v1/health')
  }

  // Get trending videos
  async getTrending(): Promise<Video[]> {
    return this.request('/api/v1/trending')
  }

  // Get video details
  async getVideo(id: number): Promise<Video> {
    return this.request(`/api/v1/videos/${id}`)
  }

  // Search videos
  async search(query: string, limit: number = 20): Promise<Video[]> {
    return this.request(`/api/v1/search?q=${encodeURIComponent(query)}&limit=${limit}`)
  }

  // Get categories
  async getCategories(): Promise<string[]> {
    return this.request('/api/v1/categories')
  }

  // Get insights
  async getInsights(): Promise<AIInsight[]> {
    return this.request('/api/v1/insights')
  }

  // Get sources
  async getSources(): Promise<any[]> {
    return this.request('/api/v1/sources')
  }

  // Trigger discovery
  async triggerDiscovery(category?: string): Promise<{ message: string; job_id: string }> {
    const params = category ? `&category=${encodeURIComponent(category)}` : ''
    return this.request(`/api/v1/discover${params}`)
  }
}

export const api = new APIClient(API_URL)
export type { Video, AIInsight, Category, HealthResponse }