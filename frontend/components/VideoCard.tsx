"use client"
import { useState } from "react"
import { motion } from "framer-motion"
import { Play, ExternalLink, CheckCircle, Eye, TrendingUp, CalendarDays, Film, Clapperboard } from "lucide-react"
import { getContentType, formatCompactCount } from "@/lib/content-type"
import { resolveThumbnailUrl } from "@/lib/api"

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
  verified_like_count?: number | null
  verified_comment_count?: number | null
  viral_score: number | null
  ranking_position: number | null
  verification_confidence: number
  trending_rank: number | null
  published_at?: string | null
  virality_status?: "viral_by_views" | "high_engagement" | "some_engagement" | "insufficient_data"
  virality_evidence?: string
  source_metadata?: Record<string, unknown>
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
  const [thumbnailFailed, setThumbnailFailed] = useState(false)
  const views = (n: number | null) => n === null || n === undefined ? "Views unavailable" : `${formatCompactCount(n)} views`
  const thumbnailSrc = resolveThumbnailUrl(video.thumbnail_url, video.source_platform)
  const reactionCount = typeof video.source_metadata?.reaction_count === "number"
    ? video.source_metadata.reaction_count as number
    : null
  const published = video.published_at ? new Date(video.published_at) : null
  const datePrecision = String(video.source_metadata?.published_at_precision || "")
  const dateText = published && !Number.isNaN(published.getTime()) ? published.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : null
  const uploadDateStatus = String(video.source_metadata?.upload_date_status || "")
  const dateLabel = dateText
    ? `${datePrecision === "index_estimate" ? "Indexed: " : datePrecision === "relative_estimate" ? "Approx. " : ""}${dateText}`
    : uploadDateStatus === "unavailable_search_index_freshness_applied"
      ? "Recent index · upload date unavailable"
      : "Upload date unavailable"
  return (
    <motion.article className="video-card" initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .22, delay: Math.min(index * .035, .2) }}>
      <a className="video-thumb" href={video.original_url} target="_blank" rel="noopener noreferrer" aria-label={`Watch ${video.title}`}>
        {thumbnailSrc && !thumbnailFailed ? <img src={thumbnailSrc} alt={video.title} loading="lazy" onError={() => setThumbnailFailed(true)} /> : <div className="thumb-placeholder"><Play size={34} /><span>Preview unavailable</span></div>}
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
          <span title="Views reported by source"><Eye size={13} /> {views(video.verified_view_count)}</span>
          {video.viral_score !== null && video.viral_score !== undefined && <span className="score" title="Heuristic trend signal, not proof of virality"><TrendingUp size={13} /> Trend signal {Math.round(video.viral_score)}</span>}
          {video.virality_status === "viral_by_views" && <span className="virality-indicator viral" title={video.virality_evidence || "Source-reported view threshold reached"}>Viral candidate</span>}
          {video.virality_status === "high_engagement" && <span className="virality-indicator engaged" title={video.virality_evidence || "High source-reported engagement"}>High engagement</span>}
          <span title="Likes reported by source">♥ {video.verified_like_count != null ? `${formatCompactCount(video.verified_like_count)} likes` : "Likes unavailable"}</span>
          {reactionCount !== null && video.verified_like_count == null && <span title="Total reactions reported by source">{formatCompactCount(reactionCount)} reactions</span>}
          <span title="Comments reported by source">{video.verified_comment_count != null ? `${formatCompactCount(video.verified_comment_count)} comments` : "Comments unavailable"}</span>
          <span><CalendarDays size={13} /> {dateLabel}</span>
        </div>
        <div className="video-card-footer">
          <span className="confidence-label">{video.verification_confidence > 0 ? `${Math.round(video.verification_confidence * 100)}% source confidence` : "Source confidence unavailable"}</span>
          <a className="video-open-link" href={video.original_url} target="_blank" rel="noopener noreferrer">Watch video <ExternalLink size={14} /></a>
        </div>
      </div>
    </motion.article>
  )
}
