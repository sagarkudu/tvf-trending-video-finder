"use client"

import { motion } from 'framer-motion'
import { Lightbulb, TrendingUp } from 'lucide-react'

interface AIInsight {
  id: number
  title: string
  content: string
  confidence: number
}

interface InsightCardProps {
  insight: AIInsight
}

export function InsightCard({ insight }: InsightCardProps) {
  return (
    <motion.div
      className="bg-gradient-to-br from-primary/10 to-secondary/10 rounded-xl p-4 shadow-sm hover:shadow-md transition-shadow"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      whileHover={{ y: -2 }}
    >
      <div className="flex items-start gap-3">
        <div className="bg-primary/20 rounded-full p-2 shrink-0">
          <Lightbulb className="h-5 w-5 text-primary" />
        </div>
        <div className="flex-1">
          <h3 className="font-bold text-sm mb-1">{insight.title}</h3>
          <p className="text-xs text-muted-foreground line-clamp-3 mb-3">
            {insight.content}
          </p>
          <div className="flex items-center justify-between text-xs">
            <span className="text-muted-foreground flex items-center gap-1">
              <TrendingUp className="h-3 w-3" />
              Confidence: {Math.round(insight.confidence * 100)}%
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  )
}