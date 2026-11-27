/** Mock data for Phase 1 - Responsive homepage with mock data */

export interface MockVideo {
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

export interface MockInsight {
  id: number
  title: string
  content: string
  confidence: number
}

export const MOCK_VIDEOS: MockVideo[] = [
  {
    id: 1,
    title: "AI Breakthrough: GPT-5 Achieves Human-Level Reasoning",
    description: "Researchers demonstrate unprecedented capabilities in the latest language model, showing reasoning abilities that match human experts across multiple domains.",
    original_url: "https://example.com/video/ai-breakthrough-gpt5",
    thumbnail_url: "https://picsum.photos/seed/ai-breakthrough/800/450",
    creator_name: "Tech Insights Daily",
    source_platform: "YouTube",
    category: "artificial_intelligence",
    verified_view_count: 2850000,
    viral_score: 94,
    ranking_position: 1,
    verification_confidence: 0.95,
    trending_rank: 1,
  },
  {
    id: 2,
    title: "Quantum Computing Milestone: 1000-Qubit Processor Unveiled",
    description: "Major tech company reveals breakthrough quantum processor that could revolutionize cryptography, drug discovery, and climate modeling.",
    original_url: "https://example.com/video/quantum-milestone",
    thumbnail_url: "https://picsum.photos/seed/quantum-computing/800/450",
    creator_name: "Science Today",
    source_platform: "Vimeo",
    category: "technology",
    verified_view_count: 1920000,
    viral_score: 91,
    ranking_position: 2,
    verification_confidence: 0.93,
    trending_rank: 2,
  },
  {
    id: 3,
    title: "SpaceX Starship Successful Orbital Test Flight",
    description: "Historic achievement as Starship completes full orbital mission, paving the way for Mars colonization and satellite deployment.",
    original_url: "https://example.com/video/starship-orbital",
    thumbnail_url: "https://picsum.photos/seed/spacex-starship/800/450",
    creator_name: "Space News Network",
    source_platform: "YouTube",
    category: "science",
    verified_view_count: 4100000,
    viral_score: 89,
    ranking_position: 3,
    verification_confidence: 0.97,
    trending_rank: 3,
  },
  {
    id: 4,
    title: "Revolutionary Battery Tech: 1000-Mile EV Range Achieved",
    description: "New solid-state battery technology demonstrated in production vehicle, eliminating range anxiety for electric vehicles.",
    original_url: "https://example.com/video/battery-breakthrough",
    thumbnail_url: "https://picsum.photos/seed/battery-tech/800/450",
    creator_name: "Auto Innovation",
    source_platform: "Dailymotion",
    category: "technology",
    verified_view_count: 1650000,
    viral_score: 87,
    ranking_position: 4,
    verification_confidence: 0.90,
    trending_rank: 4,
  },
  {
    id: 5,
    title: "Climate Solution: Direct Air Capture at Gigaton Scale",
    description: "Carbon removal technology reaches commercial viability, offering hope for reversing atmospheric CO2 concentrations.",
    original_url: "https://example.com/video/climate-capture",
    thumbnail_url: "https://picsum.photos/seed/climate-capture/800/450",
    creator_name: "Green Future",
    source_platform: "Vimeo",
    category: "science",
    verified_view_count: 890000,
    viral_score: 85,
    ranking_position: 5,
    verification_confidence: 0.88,
    trending_rank: 5,
  },
  {
    id: 6,
    title: "Neuralink Human Trial Shows Promising Results",
    description: "First human patient demonstrates thought-controlled computer interaction, marking milestone in brain-computer interfaces.",
    original_url: "https://example.com/video/neuralink-trial",
    thumbnail_url: "https://picsum.photos/seed/neuralink/800/450",
    creator_name: "Medical Futures",
    source_platform: "YouTube",
    category: "health_and_fitness",
    verified_view_count: 3200000,
    viral_score: 92,
    ranking_position: 6,
    verification_confidence: 0.94,
    trending_rank: 6,
  },
  {
    id: 7,
    title: "Fusion Energy Breakthrough: Net Energy Gain Achieved",
    description: "National laboratory confirms sustained fusion reaction producing more energy than consumed, a historic first.",
    original_url: "https://example.com/video/fusion-breakthrough",
    thumbnail_url: "https://picsum.photos/seed/fusion-energy/800/450",
    creator_name: "Physics World",
    source_platform: "YouTube",
    category: "science",
    verified_view_count: 550000,
    viral_score: 88,
    ranking_position: 7,
    verification_confidence: 0.91,
    trending_rank: 7,
  },
  {
    id: 8,
    title: "AI Discovers New Antibiotic Class After 30-Year Gap",
    description: "Machine learning identifies novel antibiotics effective against resistant superbugs, potentially saving millions of lives.",
    original_url: "https://example.com/video/ai-antibiotic",
    thumbnail_url: "https://picsum.photos/seed/ai-antibiotic/800/450",
    creator_name: "Medical AI Research",
    source_platform: "Vimeo",
    category: "health_and_fitness",
    verified_view_count: 1100000,
    viral_score: 86,
    ranking_position: 8,
    verification_confidence: 0.89,
    trending_rank: 8,
  },
  {
    id: 9,
    title: "Web3 Revolution: Decentralized Social Media Gains 100M Users",
    description: "Blockchain-based social platform reaches mainstream adoption, challenging centralized social media dominance.",
    original_url: "https://example.com/video/web3-social",
    thumbnail_url: "https://picsum.photos/seed/web3-social/800/450",
    creator_name: "Crypto Weekly",
    source_platform: "Dailymotion",
    category: "technology",
    verified_view_count: 780000,
    viral_score: 82,
    ranking_position: 9,
    verification_confidence: 0.85,
    trending_rank: 9,
  },
  {
    id: 10,
    title: "Robotics Breakthrough: Humanoid Robots Enter Manufacturing",
    description: "General-purpose humanoid robots deployed in automotive factories, performing complex assembly tasks alongside humans.",
    original_url: "https://example.com/video/humanoid-robots",
    thumbnail_url: "https://picsum.photos/seed/humanoid-robots/800/450",
    creator_name: "Robotics Today",
    source_platform: "YouTube",
    category: "technology",
    verified_view_count: 2100000,
    viral_score: 90,
    ranking_position: 10,
    verification_confidence: 0.92,
    trending_rank: 10,
  },
]

export const MOCK_INSIGHTS: MockInsight[] = [
  {
    id: 1,
    title: "AI & Science Dominate Viral Content",
    content: "7 of the top 10 trending videos are AI or science-related, indicating strong public appetite for breakthrough technology content. AI breakthrough videos average 2.3M views.",
    confidence: 0.92,
  },
  {
    id: 2,
    title: "Cross-Platform Verification Strengthens Trust",
    content: "Videos appearing on 3+ platforms show 40% higher verification confidence. YouTube remains primary source but Vimeo and Dailymotion provide valuable cross-validation.",
    confidence: 0.88,
  },
  {
    id: 3,
    title: "Health Tech Emerging as Viral Category",
    content: "Medical AI and neural interface content showing rapid growth velocity. Neuralink trial video gained 3.2M views in 48 hours, highest acceleration rate this week.",
    confidence: 0.85,
  },
]

export const MOCK_CATEGORIES = [
  "technology",
  "artificial_intelligence",
  "science",
  "health_and_fitness",
  "entertainment",
  "gaming",
  "education",
  "business",
  "finance",
  "travel",
  "food",
  "lifestyle",
  "music",
  "news",
  "comedy",
]

export async function getMockTrending(): Promise<MockVideo[]> {
  // Simulate API delay
  await new Promise(resolve => setTimeout(resolve, 100))
  return MOCK_VIDEOS
}

export async function getMockInsights(): Promise<MockInsight[]> {
  await new Promise(resolve => setTimeout(resolve, 100))
  return MOCK_INSIGHTS
}

export async function getMockCategories(): Promise<string[]> {
  await new Promise(resolve => setTimeout(resolve, 50))
  return MOCK_CATEGORIES
}