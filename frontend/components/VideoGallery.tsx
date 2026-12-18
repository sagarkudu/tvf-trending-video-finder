"use client"

import { useCallback, useEffect, useMemo, useState } from "react"
import { motion } from "framer-motion"
import { ChevronLeft, ChevronRight, Pause, Play } from "lucide-react"
import { VideoCard } from "./VideoCard"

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
  appearances?: number
  best_rank?: number
}

interface VideoGalleryProps {
  videos: Video[]
  autoPlay?: boolean
  autoPlayInterval?: number
  showNavigation?: boolean
  showIndicators?: boolean
  pauseOnHover?: boolean
  cardsToShow?: { desktop: number; tablet: number; mobile: number }
}

export function VideoGallery({
  videos,
  autoPlay = false,
  autoPlayInterval = 5000,
  showNavigation = true,
  showIndicators = true,
  pauseOnHover = true,
  cardsToShow = { desktop: 3, tablet: 2, mobile: 1 },
}: VideoGalleryProps) {
  const [page, setPage] = useState(0)
  const [visibleCards, setVisibleCards] = useState(cardsToShow.desktop)
  const [isPlaying, setIsPlaying] = useState(autoPlay)
  const [isHovered, setIsHovered] = useState(false)

  useEffect(() => {
    const update = () => {
      const width = window.innerWidth
      setVisibleCards(width < 640 ? cardsToShow.mobile : width < 1024 ? cardsToShow.tablet : cardsToShow.desktop)
    }
    update()
    window.addEventListener("resize", update)
    return () => window.removeEventListener("resize", update)
  }, [cardsToShow.desktop, cardsToShow.tablet, cardsToShow.mobile])

  const uniqueVideos = useMemo(() => {
    const seen = new Set<string>()
    return videos.filter(video => {
      const raw = String(video.original_url || "").trim()
      if (!raw) return false
      let identity = raw.toLowerCase().replace(/\/$/, "")
      try {
        const parsed = new URL(raw)
        const host = parsed.hostname.toLowerCase().replace(/^www\./, "")
        const youtubeId = host === "youtu.be"
          ? parsed.pathname.split("/").filter(Boolean)[0]
          : host.endsWith("youtube.com")
            ? parsed.searchParams.get("v") || parsed.pathname.match(/^\/(?:shorts|live|embed)\/([^/]+)/)?.[1]
            : null
        if (youtubeId) identity = `youtube:${youtubeId.toLowerCase()}`
      } catch { /* Keep normalized raw URL as identity. */ }
      if (seen.has(identity)) return false
      seen.add(identity)
      return true
    })
  }, [videos])
  const pageCount = Math.max(1, Math.ceil(uniqueVideos.length / visibleCards))
  const currentPage = Math.min(Math.max(0, page), Math.max(0, pageCount - 1))
  const visibleVideos = useMemo(
    () => uniqueVideos.slice(currentPage * visibleCards, (currentPage + 1) * visibleCards),
    [uniqueVideos, currentPage, visibleCards],
  )

  useEffect(() => {
    setPage(0)
  }, [uniqueVideos])
  useEffect(() => {
    if (!autoPlay || !isPlaying || isHovered || pageCount <= 1) return
    const timer = window.setInterval(() => setPage(p => (p + 1) % pageCount), autoPlayInterval)
    return () => window.clearInterval(timer)
  }, [autoPlay, isPlaying, isHovered, pageCount, autoPlayInterval])

  const previous = useCallback(() => setPage(p => (p - 1 + pageCount) % pageCount), [pageCount])
  const next = useCallback(() => setPage(p => (p + 1) % pageCount), [pageCount])

  if (!uniqueVideos.length) {
    return <div className="empty-state gallery-empty" role="status"><div className="empty-icon">📭</div><strong>No videos in this view yet</strong><p>Try another category, refresh discovery, or check the connected source permissions.</p></div>
  }

  return (
    <section className="video-gallery" aria-label="Video results" onMouseEnter={() => pauseOnHover && setIsHovered(true)} onMouseLeave={() => pauseOnHover && setIsHovered(false)}>
      <div className="gallery-toolbar">
        <span className="gallery-count">Showing <strong>{currentPage * visibleCards + 1}–{Math.min((currentPage + 1) * visibleCards, videos.length)}</strong> of <strong>{videos.length}</strong> videos</span>
        <div className="gallery-controls">
          {autoPlay && pageCount > 1 && <button className="gallery-control" onClick={() => setIsPlaying(v => !v)} aria-label={isPlaying ? "Pause carousel" : "Play carousel"}>{isPlaying ? <Pause size={15}/> : <Play size={15}/>}</button>}
          {showNavigation && pageCount > 1 && <>
            <button className="gallery-control" onClick={previous} aria-label="Previous videos"><ChevronLeft size={18}/></button>
            <span className="gallery-page">{currentPage + 1} / {pageCount}</span>
            <button className="gallery-control" onClick={next} aria-label="Next videos"><ChevronRight size={18}/></button>
          </>}
        </div>
      </div>
      <div className="video-gallery-grid" style={{ gridTemplateColumns: `repeat(${visibleCards}, minmax(0, 1fr))` }}>
        {visibleVideos.map((video, index) => <motion.div key={video.id ?? `${video.original_url}-${index}`} initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .22, delay: index * .04 }}><VideoCard video={video} index={index}/></motion.div>)}
      </div>
      {showIndicators && pageCount > 1 && <div className="gallery-pagination" aria-label="Video pages">{Array.from({length: pageCount}, (_, i) => <button key={i} className={`gallery-page-dot ${i === currentPage ? "active" : ""}`} onClick={() => setPage(i)} aria-label={`Go to page ${i + 1}`} aria-current={i === currentPage ? "page" : undefined}/>)}</div>}
    </section>
  )
}

export type { Video }
