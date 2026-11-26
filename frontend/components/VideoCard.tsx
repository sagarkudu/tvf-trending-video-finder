"use client"

import { motion } from 'framer-motion'
import Image from 'next/image'
import { Play, ExternalLink, CheckCircle, Clock, Eye, TrendingUp } from 'lucide-react'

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

interface VideoCardProps {
  video: Video
  index: number
  isVisible?: boolean
}

export function VideoCard({ video, index, isVisible = true }: VideoCardProps) {
  const formatViews = (count: number | null) => {
    if (!count) return '—'
    if (count >= 1000000) return `${(count / 1000000).toFixed(1)}M`
    if (count >= 1000) return `${(count / 1000).toFixed(1)}K`
    return count.toString()
  }

  const formatScore = (score: number | null) => {
    if (score === null) return '—'
    return `${Math.round(score)}`
  }

  return (
    <motion.div
      className={`bg-card rounded-xl overflow-hidden shadow-lg transition-all duration-300 ${
        isVisible ? 'scale-100 shadow-xl' : 'scale-95 opacity-50'
      }`}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      whileHover={{ scale: 1.02 }}
      whileTap={{ scale: 0.98 }}
    >
      <div className="relative">
        {video.thumbnail_url ? (
          <Image
            src={video.thumbnail_url}
            alt={video.title}
            width={400}
            height={225}
            className="w-full aspect-video object-cover"
            onError={(e) => {
              e.currentTarget.src = '/placeholder-thumbnail.jpg'
            }}
          />
        ) : (
          <div className="w-full aspect-video bg-gradient-to-br from-primary to-secondary flex items-center justify-center">
            <Play className="h-12 w-12 text-primary-foreground" />
          </div>
        )}

        {/* Ranking badge */}
        {video.trending_rank && (
          <div className="absolute top-3 right-3 bg-black/70 text-white text-xs font-bold px-2 py-1 rounded-full">
            #{video.trending_rank}
          </div>
        )}

        {/* Verification badge */}
        {video.verification_confidence > 0.8 && (
          <div className="absolute top-3 left-3 bg-green-500/80 text-white text-xs px-2 py-1 rounded-full flex items-center gap-1">
            <CheckCircle className="h-3 w-3" />
            <span>Verified</span>
          </div>
        )}
      </div>

      <div className="p-4">
        <h3 className="font-bold text-sm line-clamp-2 mb-2">
          {video.title}
        </h3>

        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground mb-3">
          {video.creator_name && (
            <span className="font-medium text-foreground">{video.creator_name}</span>
          )}
          {video.source_platform && (
            <span>{video.source_platform}</span>
          )}
          {video.category && (
            <span className="px-2 py-0.5 bg-secondary rounded-full">{video.category.replace('_', ' ')}</span>
          )}
        </div>

        <div className="flex items-center justify-between text-xs">
          <div className="flex items-center gap-3">
            {video.viral_score && (
              <span className="text-primary font-bold">
                <TrendingUp className="h-3 w-3 inline mr-1" />
                Score: {formatScore(video.viral_score)}
              </span>
            )}
            {video.verified_view_count && (
              <span className="text-muted-foreground">
                <Eye className="h-3 w-3 inline mr-1" />
                {formatViews(video.verified_view_count)} views
              </span>
            )}
          </div>

          <a
            href={video.original_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary hover:text-primary/80 transition-colors"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>
    </motion.div>
  )
}