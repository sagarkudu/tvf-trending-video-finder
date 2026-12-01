"use client"

import { useState, useEffect, useRef, useCallback } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react'
import { VideoCard } from './VideoCard'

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
  autoPlay?: boolean
  autoPlayInterval?: number
  showNavigation?: boolean
  showIndicators?: boolean
  pauseOnHover?: boolean
  cardsToShow?: {
    desktop: number
    tablet: number
    mobile: number
  }
}

export function VideoGallery({
  videos,
  autoPlay = true,
  autoPlayInterval = 4000,
  showNavigation = true,
  showIndicators = true,
  pauseOnHover = true,
  cardsToShow = { desktop: 5, tablet: 3, mobile: 1 },
}: VideoGalleryProps) {
  const [currentIndex, setCurrentIndex] = useState(0)
  const [isPlaying, setIsPlaying] = useState(autoPlay)
  const [isHovered, setIsHovered] = useState(false)
  const [touchStart, setTouchStart] = useState<number | null>(null)
  const containerRef = useRef<HTMLDivElement>(null)
  const animationRef = useRef<number | null>(null)

  const totalVideos = videos.length
  const visibleCards = getVisibleCards()
  const maxIndex = Math.max(0, totalVideos - visibleCards)

  // Get number of visible cards based on screen width
  function getVisibleCards(): number {
    if (typeof window === 'undefined') return cardsToShow.desktop
    const width = window.innerWidth
    if (width < 640) return cardsToShow.mobile
    if (width < 900) return cardsToShow.tablet
    return cardsToShow.desktop
  }

  // Handle window resize
  useEffect(() => {
    const handleResize = () => {
      setCurrentIndex(prev => Math.min(prev, Math.max(0, totalVideos - getVisibleCards())))
    }
    window.addEventListener('resize', handleResize)
    return () => window.removeEventListener('resize', handleResize)
  }, [totalVideos])

  // Auto-play logic
  useEffect(() => {
    if (!isPlaying || isHovered || totalVideos <= visibleCards) return

    const interval = setInterval(() => {
      setCurrentIndex(prev => {
        const next = prev + 1
        return next > maxIndex ? 0 : next
      })
    }, autoPlayInterval)

    return () => clearInterval(interval)
  }, [isPlaying, isHovered, autoPlayInterval, maxIndex, totalVideos, visibleCards])

  // Navigation functions
  const goToNext = useCallback(() => {
    setCurrentIndex(prev => {
      const next = prev + 1
      return next > maxIndex ? 0 : next
    })
  }, [maxIndex])

  const goToPrev = useCallback(() => {
    setCurrentIndex(prev => {
      const prevIndex = prev - 1
      return prevIndex < 0 ? maxIndex : prevIndex
    })
  }, [maxIndex])

  const goToIndex = useCallback((index: number) => {
    setCurrentIndex(Math.max(0, Math.min(index, maxIndex)))
  }, [maxIndex])

  const togglePlay = useCallback(() => {
    setIsPlaying(prev => !prev)
  }, [])

  // Touch/swipe handling
  const handleTouchStart = (e: React.TouchEvent) => {
    setTouchStart(e.touches[0].clientX)
  }

  const handleTouchMove = (e: React.TouchEvent) => {
    if (touchStart === null) return
    const touchEnd = e.touches[0].clientX
    const diff = touchStart - touchEnd

    if (Math.abs(diff) > 50) { // Minimum swipe distance
      if (diff > 0) {
        goToNext()
      } else {
        goToPrev()
      }
      setTouchStart(null)
    }
  }

  const handleTouchEnd = () => {
    setTouchStart(null)
  }

  // Keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowLeft') goToPrev()
      if (e.key === 'ArrowRight') goToNext()
      if (e.key === ' ') {
        e.preventDefault()
        togglePlay()
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [goToPrev, goToNext, togglePlay])

  if (!videos.length) {
    return (
      <div className="empty-state" role="status">
        <div className="empty-icon">📭</div>
        <p>No videos found. Try another category or search term.</p>
      </div>
    )
  }

  // Calculate visible videos
  const visibleVideos = videos.slice(currentIndex, currentIndex + visibleCards)

  // Card width calculation (percentage based on visible cards)
  const cardWidthPercent = 100 / visibleCards

  return (
    <div
      ref={containerRef}
      className="video-gallery"
      onMouseEnter={() => pauseOnHover && setIsHovered(true)}
      onMouseLeave={() => pauseOnHover && setIsHovered(false)}
      onTouchStart={handleTouchStart}
      onTouchMove={handleTouchMove}
      onTouchEnd={handleTouchEnd}
      role="region"
      aria-label="Trending videos gallery"
      aria-roledescription="carousel"
    >
      {/* Navigation - Previous */}
      {showNavigation && totalVideos > visibleCards && (
        <motion.button
          className="gallery-nav gallery-nav--prev"
          onClick={goToPrev}
          aria-label="Previous videos"
          initial={{ opacity: 0, x: 20 }}
          animate={{ opacity: isHovered || isPlaying ? 1 : 0.6, x: 0 }}
          transition={{ duration: 0.2 }}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
        >
          <ChevronLeft size={24} />
        </motion.button>
      )}

      {/* Video Track */}
      <div className="video-track" style={{ transform: `translateX(-${(currentIndex / Math.max(1, totalVideos)) * 100}%)` }}>
        <AnimatePresence mode="wait">
          <motion.div
            key={`track-${currentIndex}`}
            className="video-track-inner"
            initial={{ x: 50, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={{ x: -50, opacity: 0 }}
            transition={{ duration: 0.4, ease: [0.25, 0.46, 0.45, 0.94] }}
            style={{
              display: 'flex',
              gap: '20px',
              width: `${totalVideos * cardWidthPercent}%`,
            }}
          >
            {visibleVideos.map((video, index) => (
              <motion.div
                key={video.id ?? `video-${currentIndex}-${index}`}
                className="video-card-wrapper"
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ duration: 0.3, delay: index * 0.05 }}
                style={{
                  flex: `0 0 ${cardWidthPercent}%`,
                  minWidth: 0,
                }}
              >
                <VideoCard video={video} index={currentIndex + index} />
              </motion.div>
            ))}
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Navigation - Next */}
      {showNavigation && totalVideos > visibleCards && (
        <motion.button
          className="gallery-nav gallery-nav--next"
          onClick={goToNext}
          aria-label="Next videos"
          initial={{ opacity: 0, x: -20 }}
          animate={{ opacity: isHovered || isPlaying ? 1 : 0.6, x: 0 }}
          transition={{ duration: 0.2 }}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
        >
          <ChevronRight size={24} />
        </motion.button>
      )}

      {/* Position Indicators */}
      {showIndicators && totalVideos > visibleCards && (
        <motion.div
          className="gallery-indicators"
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3, delay: 0.2 }}
        >
          {Array.from({ length: maxIndex + 1 }, (_, i) => (
            <motion.button
              key={i}
              className={`indicator ${i === currentIndex ? 'active' : ''}`}
              onClick={() => goToIndex(i)}
              aria-label={`Go to page ${i + 1}`}
              aria-current={i === currentIndex ? 'true' : 'false'}
              initial={{ scale: 0.8 }}
              animate={{ scale: i === currentIndex ? 1.2 : 1 }}
              transition={{ duration: 0.2, ease: 'easeOut' }}
            />
          ))}
        </motion.div>
      )}

      {/* Play/Pause Toggle */}
      {autoPlay && totalVideos > visibleCards && (
        <motion.button
          className="gallery-play-toggle"
          onClick={togglePlay}
          aria-label={isPlaying ? 'Pause auto-scroll' : 'Resume auto-scroll'}
          initial={{ opacity: 0, scale: 0.8 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.2 }}
          whileHover={{ scale: 1.1 }}
          whileTap={{ scale: 0.95 }}
        >
          {isPlaying ? <Pause size={20} /> : <Play size={20} />}
        </motion.button>
      )}

      {/* Progress Bar for Auto-Play */}
      {autoPlay && isPlaying && !isHovered && totalVideos > visibleCards && (
        <motion.div
          className="gallery-progress"
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{ duration: autoPlayInterval / 1000, ease: 'linear' }}
          key={currentIndex}
        />
      )}

      <style jsx>{`
        .video-gallery {
          position: relative;
          overflow: hidden;
        }
        .video-track {
          overflow: hidden;
          width: 100%;
        }
        .video-track-inner {
          will-change: transform;
        }
        .video-card-wrapper {
          display: flex;
          flex-direction: column;
        }
        .gallery-nav {
          position: absolute;
          top: 50%;
          transform: translateY(-50%);
          z-index: 10;
          width: 48px;
          height: 48px;
          border-radius: 50%;
          background: rgba(9, 13, 24, 0.9);
          border: 1px solid rgba(139, 124, 255, 0.3);
          color: #eef2ff;
          display: flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
          backdrop-filter: blur(10px);
          transition: all 0.2s ease;
        }
        .gallery-nav:hover {
          background: rgba(139, 124, 255, 0.2);
          border-color: #8b7cff;
        }
        .gallery-nav:focus-visible {
          outline: 2px solid #8b7cff;
          outline-offset: 2px;
        }
        .gallery-nav--prev {
          left: -16px;
        }
        .gallery-nav--next {
          right: -16px;
        }
        .gallery-indicators {
          display: flex;
          justify-content: center;
          gap: 8px;
          margin-top: 16px;
          padding: 0 16px;
        }
        .indicator {
          width: 10px;
          height: 10px;
          border-radius: 50%;
          background: rgba(148, 163, 184, 0.3);
          border: none;
          cursor: pointer;
          transition: all 0.2s ease;
        }
        .indicator:hover {
          background: #8b7cff;
        }
        .indicator.active {
          background: #8b7cff;
          box-shadow: 0 0 12px #8b7cff;
        }
        .indicator:focus-visible {
          outline: 2px solid #8b7cff;
          outline-offset: 2px;
        }
        .gallery-play-toggle {
          position: absolute;
          bottom: 16px;
          right: 16px;
          z-index: 10;
          width: 40px;
          height: 40px;
          border-radius: 50%;
          background: rgba(9, 13, 24, 0.9);
          border: 1px solid rgba(139, 124, 255, 0.3);
          color: #eef2ff;
          display: flex;
          align-items: center;
          justify-content: center;
          cursor: pointer;
          backdrop-filter: blur(10px);
        }
        .gallery-play-toggle:hover {
          background: rgba(139, 124, 255, 0.2);
          border-color: #8b7cff;
        }
        .gallery-progress {
          position: absolute;
          bottom: 0;
          left: 0;
          height: 3px;
          background: linear-gradient(90deg, #8b7cff, #4e8cff);
          transform-origin: left center;
          z-index: 5;
        }
        .empty-state {
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          padding: 60px 20px;
          text-align: center;
          color: #929bb0;
          border: 1px dashed #263148;
          border-radius: 16px;
          background: rgba(255, 255, 255, 0.02);
        }
        .empty-icon {
          font-size: 48px;
          margin-bottom: 16px;
          opacity: 0.5;
        }

        @media (max-width: 900px) {
          .gallery-nav--prev { left: 4px; }
          .gallery-nav--next { right: 4px; }
          .gallery-nav { width: 40px; height: 40px; }
        }
        @media (max-width: 640px) {
          .gallery-nav { display: none; }
          .gallery-indicators { gap: 6px; margin-top: 12px; }
          .indicator { width: 8px; height: 8px; }
          .gallery-play-toggle { width: 36px; height: 36px; bottom: 12px; right: 12px; }
        }
      `}</style>
    </div>
  )
}

// Export types for consumers
export type { Video }