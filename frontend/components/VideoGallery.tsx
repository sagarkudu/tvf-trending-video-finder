"use client"

import { VideoCard } from './VideoCard'

interface Video {
  id: number | null; title: string; description: string | null; original_url: string
  thumbnail_url: string | null; creator_name: string | null; source_platform: string | null
  category: string | null; verified_view_count: number | null; viral_score: number | null
  ranking_position: number | null; verification_confidence: number; trending_rank: number | null
}

export function VideoGallery({ videos }: { videos: Video[]; currentIndex?: number; onIndexChange?: (index: number) => void }) {
  if (!videos.length) return <div className="empty-state">No videos found. Try another category or search term.</div>
  return <div className="video-grid">{videos.map((video, index) => <VideoCard key={video.id ?? index} video={video} index={index} />)}</div>
}
