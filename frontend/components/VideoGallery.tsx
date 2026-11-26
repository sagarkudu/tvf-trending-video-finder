
"use client"

import { motion } from 'framer-motion'
import { ChevronLeft, ChevronRight } from 'lucide-react'
import { VideoCard } from './VideoCard'
import { useSwipeable } from 'react-swipeable'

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

interface VideoGalleryProps {
  videos: Video[]
  currentIndex: number
  onIndexChange: (index: number) => void
}

export function VideoGallery({
  videos,
  currentIndex,
  onIndexChange
}: VideoGalleryProps) {
  const visibleCount = 5
  const canScrollLeft = currentIndex > 0
  const canScrollRight = currentIndex < videos.length - 1

  const swipeable = useSwipeable({
    onSwipedLeft: () => {
      if (canScrollRight) {
        onIndexChange(currentIndex + 1)
      }
    },
    onSwipedRight: () => {
      if (canScrollLeft) {
        onIndexChange(currentIndex - 1)
      }
    },
    preventScrollOnSwipe: true,
    trackMouse: true
  })

  if (videos.length === 0) {
    return (
      <div className="text-center py-12">
        <p className="text-muted-foreground">
          No trending videos found
        </p>
      </div>
    )
  }

  const half = Math.floor(visibleCount / 2)
  const start = Math.max(0, currentIndex - half)
  const end = Math.min(videos.length, start + visibleCount)

  const visibleVideos = []

  for (let i = start; i < end; i++) {
    visibleVideos.push({
      video: videos[i],
      index: i,
      isActive: i === currentIndex,
      isNearActive: Math.abs(i - currentIndex) <= 1
    })
  }

  return (
    <div className="relative">

      {/* Previous button */}
      {canScrollLeft && (
        <button
          onClick={() => onIndexChange(currentIndex - 1)}
          className="absolute left-0 top-1/2 -translate-y-1/2 z-10 bg-background/80 backdrop-blur rounded-full p-2 opacity-0 hover:opacity-100 transition-opacity"
          aria-label="Previous video"
        >
          <ChevronLeft className="h-5 w-5" />
        </button>
      )}

      {/* Next button */}
      {canScrollRight && (
        <button
          onClick={() => onIndexChange(currentIndex + 1)}
          className="absolute right-0 top-1/2 -translate-y-1/2 z-10 bg-background/80 backdrop-blur rounded-full p-2 opacity-0 hover:opacity-100 transition-opacity"
          aria-label="Next video"
        >
          <ChevronRight className="h-5 w-5" />
        </button>
      )}

      {/* Video cards */}
      <div
        className="flex gap-4 overflow-x-hidden scroll-smooth"
        {...swipeable}
      >
        {visibleVideos.map(({ video, index, isActive, isNearActive }) => (
          <motion.div
            key={video.id || index}
            className="flex-shrink-0"
            initial={{ opacity: 0, x: 20 }}
            animate={{
              opacity: 1,
              x: 0,
              scale: isActive ? 1.1 : isNearActive ? 1.05 : 1,
              zIndex: isActive ? 20 : isNearActive ? 10 : 1
            }}
            exit={{ opacity: 0, x: -20 }}
            transition={{
              type: 'spring',
              damping: 25,
              stiffness: 300
            }}
            style={{
              width: isActive ? '350px' : isNearActive ? '300px' : '250px'
            }}
          >
            <VideoCard
              video={video}
              index={index}
              isVisible={isActive || isNearActive}
            />
          </motion.div>
        ))}
      </div>

      {/* Position indicators */}
      <div className="flex justify-center gap-2 mt-6">
        {videos.map((_, index) => (
          <button
            key={index}
            onClick={() => onIndexChange(index)}
            className={`w-2 h-2 rounded-full transition-all ${
              index === currentIndex
                ? 'bg-primary w-6'
                : index >= Math.max(0, currentIndex - 1) &&
                  index <= Math.min(videos.length - 1, currentIndex + 1)
                ? 'bg-primary/50'
                : 'bg-muted'
            }`}
            aria-label={`Go to video ${index + 1}`}
          />
        ))}
      </div>

    </div>
  )
}
