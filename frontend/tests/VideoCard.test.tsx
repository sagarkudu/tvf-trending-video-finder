import { render, screen, fireEvent } from '@testing-library/react'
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
  viral_score: 85,
  ranking_position: 1,
  verification_confidence: 0.95,
  trending_rank: 1,
}

describe('VideoCard', () => {
  it('renders video title', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("Test Video Title")).toBeInTheDocument()
  })

  it('renders creator name', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("Test Creator")).toBeInTheDocument()
  })

  it('renders platform badge', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("youtube")).toBeInTheDocument()
  })

  it('renders category badge', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("technology")).toBeInTheDocument()
  })

  it('renders view count formatted', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("1M views")).toBeInTheDocument()
  })

  it('renders viral score', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("85")).toBeInTheDocument()
  })

  it('renders rank badge', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("#1")).toBeInTheDocument()
  })

  it('renders verified badge when confidence > 0.8', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("Verified")).toBeInTheDocument()
  })

  it('links to original video URL', () => {
    render(<VideoCard video={mockVideo} index={0} />)
    const link = screen.getByRole('link', { name: /open original video/i })
    expect(link).toHaveAttribute('href', 'https://youtube.com/watch?v=test')
    expect(link).toHaveAttribute('target', '_blank')
  })

  it('handles missing thumbnail gracefully', () => {
    const videoWithoutThumb = { ...mockVideo, thumbnail_url: null }
    render(<VideoCard video={videoWithoutThumb} index={0} />)
    // Should show placeholder
    expect(screen.getByTestId('play-icon')).toBeInTheDocument()
  })

  it('formats view counts correctly', () => {
    const { rerender } = render(<VideoCard video={mockVideo} index={0} />)
    expect(screen.getByText("1M views")).toBeInTheDocument()

    rerender(<VideoCard video={{ ...mockVideo, verified_view_count: 5000 }} index={0} />)
    expect(screen.getByText("5K views")).toBeInTheDocument()

    rerender(<VideoCard video={{ ...mockVideo, verified_view_count: 500 }} index={0} />)
    expect(screen.getByText("500 views")).toBeInTheDocument()
  })
})
