import { render, screen } from '@testing-library/react'
import { VideoCard } from '@/components/VideoCard'

const mockVideo = {
  id: 1,
  title: "Test Video Title",
  description: "Test description",
  original_url: "https://youtube.com/watch?v=test",
  thumbnail_url: "https://example.com/thumb.jpg",
  creator_name: "Test Creator",
  source_platform: "youtube",
  category: "technology",
  verified_view_count: 1000000,
  verified_like_count: 12000,
  verified_comment_count: 300,
  viral_score: 85,
  viral_score_basis: "heuristic trend signal, not proof of virality",
  virality_status: "viral_by_views" as const,
  virality_evidence: "100,000+ source-reported views",
  published_at: "2026-12-01T10:00:00Z",
  ranking_position: 1,
  verification_confidence: 0.95,
  trending_rank: 1,
}

describe('VideoCard', () => {
  it('renders title, source, and source-reported counts', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("Test Video Title")).toBeInTheDocument()
    expect(screen.getByText("youtube")).toBeInTheDocument()
    expect(screen.getByText("1M views")).toBeInTheDocument()
    expect(screen.getByText("12K likes")).toBeInTheDocument()
    expect(screen.getByText("300 comments")).toBeInTheDocument()
  })

  it('distinguishes a view-based viral candidate from a trend score', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("Viral candidate")).toBeInTheDocument()
    expect(screen.getByText("Trend signal 85")).toBeInTheDocument()
  })

  it('clearly marks missing source metrics and upload dates', () => {
    render(<VideoCard video={{
      ...mockVideo,
      verified_view_count: null,
      verified_like_count: null,
      verified_comment_count: null,
      published_at: null,
      virality_status: "insufficient_data",
      virality_evidence: "No public engagement counters available",
    }} index={0} />)
    expect(screen.getByText("Views unavailable")).toBeInTheDocument()
    expect(screen.getByText("Likes unavailable")).toBeInTheDocument()
    expect(screen.getByText("Comments unavailable")).toBeInTheDocument()
    expect(screen.getByText("Upload date unavailable")).toBeInTheDocument()
    expect(screen.queryByText("Viral candidate")).not.toBeInTheDocument()
  })

  it('shows high engagement without claiming verified virality', () => {
    render(<VideoCard video={{
      ...mockVideo,
      verified_view_count: null,
      verified_like_count: 12000,
      virality_status: "high_engagement",
    }} index={0} />)
    expect(screen.getByText("High engagement")).toBeInTheDocument()
    expect(screen.queryByText("Viral candidate")).not.toBeInTheDocument()
  })

  it('opens the direct source URL', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    const link = screen.getByRole('link', { name: /watch test video title/i })
    expect(link).toHaveAttribute('href', 'https://youtube.com/watch?v=test')
    expect(link).toHaveAttribute('target', '_blank')
  })
})
