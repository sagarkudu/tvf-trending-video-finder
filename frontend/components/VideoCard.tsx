"use client"
import { motion } from "framer-motion"
import { Play, ExternalLink, CheckCircle, Eye, TrendingUp, CalendarDays, Film, Clapperboard } from "lucide-react"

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
  published_at?: string | null
  source_metadata?: Record<string, unknown>
}

function getContentType(video: Video): "reel" | "video" | "unknown" {
  // Check source_metadata for explicit content type
  const metadata = video.source_metadata || {}
  const mediaType = (metadata.media_type || metadata.media_product_type || "").toString().toUpperCase()
  if (mediaType === "REELS" || mediaType === "REEL") return "reel"
  if (mediaType === "VIDEO") return "video"

  // Infer from URL patterns
  const url = video.original_url.toLowerCase()
  if (url.includes("/reel/") || url.includes("/reels/") || url.includes("fb.watch/")) return "reel"
  if (url.includes("/watch") || url.includes("/videos/") || url.includes("/tv/")) return "video"

  return "unknown"
}

function ContentTypeBadge({ video }: { video: Video }) {
  const type = getContentType(video)
  if (type === "unknown") return null
  const isReel = type === "reel"
  return (
    <span className={`content-type-badge ${isReel ? "reel" : "video"}`}>
      {isReel ? <Clapperboard size={10} /> : <Film size={10} />}
      {isReel ? "Reel" : "Video"}
    </span>
  )
}

export function VideoCard({ video, index }: { video: Video; index: number; isVisible?: boolean }) {
  const views = (n: number | null) => n === null || n === undefined ? "Not available" : n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${(n / 1e3).toFixed(1)}K` : String(n)
  const published = video.published_at ? new Date(video.published_at) : null
  const dateLabel = published && !Number.isNaN(published.getTime()) ? published.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : null
  return (
    <motion.article className="video-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .22, delay: Math.min(index * .035, .2) }}>
      <a className="video-thumb" href={video.original_url} target="_blank" rel="noopener noreferrer" aria-label={`Watch ${video.title}`}>
        {video.thumbnail_url ? <img src={video.thumbnail_url} alt={video.title} loading="lazy" onError={e => { e.currentTarget.style.display = "none" }} /> : <div className="thumb-placeholder"><Play size={34} /><span>Preview unavailable</span></div>}
        <span className="thumb-play"><Play size={17} fill="currentColor" /></span>
        {(video.trending_rank || video.ranking_position) && <span className="rank-badge">#{video.trending_rank || video.ranking_position}</span>}
        {video.verification_confidence > .8 && <span className="verified-badge"><CheckCircle size={11} /> Source verified</span>}
        <ContentTypeBadge video={video} />
      </a>
      <div className="video-body">
        <h3 className="video-title" title={video.title}>{video.title}</h3>
        {video.description && <p className="video-description">{video.description}</p>}
        <div className="video-meta">
          {video.creator_name && <span className="creator-name">{video.creator_name}</span>}
          {video.source_platform && <span className="meta-pill">{video.source_platform.replace(/_/g, " ")}</span>}
          {video.category && <span className="meta-pill">{video.category.replace(/_/g, " ")}</span>}
        </div>
        <div className="video-detail-row">
          <span><Eye size={13} /> {views(video.verified_view_count)} views</span>
          {video.viral_score !== null && video.viral_score !== undefined && <span className="score"><TrendingUp size={13} /> Signal {Math.round(video.viral_score)}</span>}
          {dateLabel && <span><CalendarDays size={13} /> {dateLabel}</span>}
        </div>
        <div className="video-card-footer">
          <span className="confidence-label">{video.verification_confidence > 0 ? `${Math.round(video.verification_confidence * 100)}% source confidence` : "Source confidence unavailable"}</span>
          <a className="video-open-link" href={video.original_url} target="_blank" rel="noopener noreferrer">Watch video <ExternalLink size={14} /></a>
        </div>
      </div>
    </motion.article>
  )
}
