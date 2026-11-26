"use client"

import { motion } from 'framer-motion'
import { ChevronDown } from 'lucide-react'

interface CategoryFilterProps {
  categories: string[]
  selected: string
  onSelect: (category: string) => void
}

export function CategoryFilter({ categories, selected, onSelect }: CategoryFilterProps) {
  return (
    <motion.div
      className="mb-6"
      initial={{ opacity: 0, y: -10 }}
      animate={{ opacity: 1, y: 0 }}
    >
      <div className="bg-card rounded-full px-4 py-2 shadow-sm inline-flex items-center gap-2">
        <select
          value={selected}
          onChange={(e) => onSelect(e.target.value)}
          className="bg-transparent text-sm font-medium focus:outline-none cursor-none"
        >
          <option value="all">All Categories</option>
          {categories.filter(c => c !== 'all').map((category) => (
            <option key={category} value={category}>
              {category.replace('_', ' ').toUpperCase()}
            </option>
          ))}
        </select>
        <ChevronDown className="h-4 w-4 text-muted-foreground" />
      </div>
    </motion.div>
  )
}