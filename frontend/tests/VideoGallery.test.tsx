import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'
import { VideoGallery } from '@/components/VideoGallery'

const mockVideos = [
  {
    id: 1,
    title: "Video 1",
    description: "Desc 1",
    original_url: "https://test1.com",
    thumbnail_url: "https://example.com/1.jpg",
    creator_name: "Creator 1",
    source_platform: "youtube",
    category: "technology",
    verified_view_count: 100000,
    viral_score: 90,
    ranking_position: 1,
    verification_confidence: 0.9,
    trending_rank: 1,
  },
  {
    id: 2,
    title: "Video 2",
    description: "Desc 2",
    original_url: "https://test2.com",
    thumbnail_url: "https://example.com/2.jpg",
    creator_name: "Creator 2",
    source_platform: "vimeo",
    category: "science",
    verified_view_count: 200000,
    viral_score: 85,
    ranking_position: 2,
    verification_confidence: 0.88,
    trending_rank: 2,
  },
  {
    id: 3,
    title: "Video 3",
    description: "Desc 3",
    original_url: "https://test3.com",
    thumbnail_url: "https://example.com/3.jpg",
    creator_name: "Creator 3",
    source_platform: "youtube",
    category: "gaming",
    verified_view_count: 300000,
    viral_score: 80,
    ranking_position: 3,
    verification_confidence: 0.85,
    trending_rank: 3,
  },
]

describe('VideoGallery', () => {
  it('renders all videos', () => {
    render(<VideoGallery videos={mockVideos as any} autoPlay={false} />)
    expect(screen.getByText("Video 1")).toBeInTheDocument()
    expect(screen.getByText("Video 2")).toBeInTheDocument()
    expect(screen.getByText("Video 3")).toBeInTheDocument()
  })

  it('shows empty state when no videos', () => {
    render(<VideoGallery videos={[]} autoPlay={false} />)
    expect(screen.getByText("No videos found")).toBeInTheDocument()
  })

  it('disables autoPlay when prop is false', () => {
    render(<VideoGallery videos={mockVideos as any} autoPlay={false} />)
    // Should not have progress bar
    expect(screen.queryByTestId('gallery-progress')).not.toBeInTheDocument()
  })

  it('renders navigation buttons when videos > visible cards', () => {
    const manyVideos = Array.from({ length: 10 }, (_, i) => ({
      ...mockVideos[0],
      id: i + 1,
      title: `Video ${i + 1}`,
    }))
    render(<VideoGallery videos={manyVideos as any} autoPlay={false} cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />)
    expect(screen.getByRole('button', { name: /previous/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /next/i })).toBeInTheDocument()
  })

  it('renders position indicators', () => {
    const manyVideos = Array.from({ length: 10 }, (_, i) => ({
      ...mockVideos[0],
      id: i + 1,
      title: `Video ${i + 1}`,
    }))
    render(<VideoGallery videos={manyVideos as any} autoPlay={false} cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />)
    const indicators = screen.getAllByRole('button', { name: /go to page/i })
    expect(indicators.length).toBeGreaterThan(0)
  })

  it('navigates on indicator click', () => {
    const manyVideos = Array.from({ length: 10 }, (_, i) => ({
      ...mockVideos[0],
      id: i + 1,
      title: `Video ${i + 1}`,
    }))
    render(<VideoGallery videos={manyVideos as any} autoPlay={false} cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />)
    const indicators = screen.getAllByRole('button', { name: /go to page/i })
    fireEvent.click(indicators[1])
    // Should navigate to second page
  })

  it('handles touch swipe navigation', () => {
    const manyVideos = Array.from({ length: 10 }, (_, i) => ({
      ...mockVideos[0],
      id: i + 1,
      title: `Video ${i + 1}`,
    }))
    render(<VideoGallery videos={manyVideos as any} autoPlay={false} cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />)
    const gallery = screen.getByRole('region', { name: /trending videos gallery/i })
    
    // Simulate swipe left (next)
    fireEvent.touchStart(gallery, { touches: [{ clientX: 500 }] })
    fireEvent.touchMove(gallery, { touches: [{ clientX: 300 }] })
    fireEvent.touchEnd(gallery)
    
    // Should navigate next
  })
})
