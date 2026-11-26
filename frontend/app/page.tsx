"use client"

import { useEffect, useState } from 'react'
import Link from 'next/link'
import Image from 'next/image'
import { Play, ExternalLink, TrendingUp, Zap, Clock, Eye, Activity } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { VideoCard } from '@/components/VideoCard'
import { CategoryFilter } from '@/components/CategoryFilter'
import { InsightCard } from '@/components/InsightCard'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { VideoGallery } from '@/components/VideoGallery'

interface Video {
  id: number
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

interface AIInsight {
  id: number
  title: string
  content: string
  confidence: number
}

interface TrendingResponse {
  id: number | null
  video_id: number | null
  position: number | null
  rank_date: string | null
  ranking_reason: string | null
  score: number | null
  video: Video | null
}

export default function HomePage() {
  const [videos, setVideos] = useState<Video[]>([])
  const [insights, setInsights] = useState<AIInsight[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [selectedCategory, setSelectedCategory] = useState<string>('all')
  const [loading, setLoading] = useState(true)
  const [currentIndex, setCurrentIndex] = useState(0)

  useEffect(() => {
    fetchData()
  }, [selectedCategory])

  const fetchData = async () => {
    setLoading(true)
    try {
      const [trendingRes, insightsRes, categoriesRes] = await Promise.allSettled([
        fetch('/api/v1/trending'),
        fetch('/api/v1/insights'),
        fetch('/api/v1/categories'),
      ])

      if (trendingRes.status === 'fulfilled' && trendingRes.value.ok) {
        const data = await trendingRes.value.json()
        const videoData = data.map((item: TrendingResponse) => ({
          ...item.video,
          trending_rank: item.position,
          viral_score: item.score,
        }))
        setVideos(videoData)
      }

      if (insightsRes.status === 'fulfilled' && insightsRes.value.ok) {
        const data = await insightsRes.value.json()
        setInsights(data)
      }

      if (categoriesRes.status === 'fulfilled' && categoriesRes.value.ok) {
        const data = await categoriesRes.value.json()
        setCategories(data)
      }
    } catch (error) {
      console.error('Error fetching data:', error)
    } finally {
      setLoading(false)
    }
  }

  const filteredVideos = selectedCategory === 'all'
    ? videos
    : videos.filter(v => v.category === selectedCategory)

  return (
    <div className="container mx-auto px-4 py-8">
      {/* Hero Section */}
      <section className="text-center mb-12">
        <motion.h1
          className="text-4xl md:text-5xl font-bold mb-4"
          initial={{ opacity: 0, y: -20 }}
          animate={{ opacity: 1, y: 0 }}
        >
          Discover What&apos;s Going Viral
        </motion.h1>
        <motion.p
          className="text-muted-foreground max-w-2xl mx-auto mb-8"
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.1 }}
        >
          AI-powered discovery of trending videos from across the internet.
          We verify authenticity and rank by viral momentum.
        </motion.p>

        {/* Stats */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
          <StatCard icon={Play} value={videos.length.toString()} label="Verified Videos" />
          <StatCard icon={Zap} value={videos.filter(v => (v.viral_score || 0) > 80).length.toString()} label="Exploding" />
          <StatCard icon={Clock} value={insights.length.toString()} label="Daily Insights" />
        </div>
      </section>

      {/* Category Filter */}
      <CategoryFilter
        categories={['all', ...categories]}
        selected={selectedCategory}
        onSelect={setSelectedCategory}
      />

      {/* Video Gallery Section */}
      <section className="mb-12">
        <div className="flex items-center justify-between mb-6">
          <h2 className="text-2xl font-bold flex items-center gap-2">
            <TrendingUp className="h-6 w-6 text-primary" />
            Top Trending Videos
          </h2>
          {loading && <LoadingSpinner />}
        </div>

        <VideoGallery
          videos={filteredVideos}
          currentIndex={currentIndex}
          onIndexChange={setCurrentIndex}
        />
      </section>

      {/* Insights Section */}
      <section className="mb-12">
        <h2 className="text-2xl font-bold mb-6 flex items-center gap-2">
          <Activity className="h-6 w-6 text-primary" />
          AI-Generated Insights
        </h2>

        <motion.div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <AnimatePresence>
            {insights.map((insight, index) => (
              <motion.div
                key={insight.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -20 }}
                transition={{ delay: index * 0.1 }}
              >
                <InsightCard insight={insight} />
              </motion.div>
            ))}
          </AnimatePresence>
        </motion.div>
      </section>

      {/* Video Grid for smaller screens */}
      <section className="md:hidden">
        <h2 className="text-2xl font-bold mb-4">All Videos</h2>
        <div className="grid grid-cols-1 gap-4">
          {filteredVideos.map((video, index) => (
            <VideoCard
              key={video.id}
              video={video}
              index={index}
              isVisible={index === currentIndex || index === currentIndex - 1 || index === currentIndex + 1}
            />
          ))}
        </div>
      </section>
    </div>
  )
}

function StatCard({ icon: Icon, value, label }: { icon: any, value: string, label: string }) {
  return (
    <div className="bg-card rounded-xl p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <Icon className="h-5 w-5 text-primary" />
        <div>
          <div className="text-2xl font-bold">{value}</div>
          <div className="text-sm text-muted-foreground">{label}</div>
        </div>
      </div>
    </div>
  )
}