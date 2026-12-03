import { filterByContentType, formatCompactCount, getContentType } from "@/lib/content-type"
import type { Video } from "@/lib/api"

const item = (url: string, metadata: Record<string, unknown> = {}): Video => ({
  id: 1, title: "test", description: null, original_url: url, thumbnail_url: null,
  creator_name: null, source_platform: "youtube", category: "other", verified_view_count: null,
  viral_score: null, ranking_position: null, verification_confidence: 0, trending_rank: null,
  source_metadata: metadata,
})

describe("content type classification", () => {
  const shorts = item("https://www.youtube.com/shorts/abc", { content_type: "short", media_type: "SHORT" })
  const youtubeVideo = item("https://www.youtube.com/watch?v=abc")
  const instagramReel = item("https://www.instagram.com/reel/abc/", { provider: "instagram", media_type: "VIDEO", media_product_type: "REELS" })
  const facebookVideo = item("https://www.facebook.com/page/videos/123", { content_type: "video" })

  it("classifies short-form and long-form items consistently", () => {
    expect(getContentType(shorts)).toBe("reel")
    expect(getContentType(instagramReel)).toBe("reel")
    expect(getContentType(youtubeVideo)).toBe("video")
    expect(getContentType(facebookVideo)).toBe("video")
  })

  it("keeps Reels out of Videos and Videos out of Reels", () => {
    const rows = [shorts, youtubeVideo, instagramReel, facebookVideo]
    expect(filterByContentType(rows, "reels")).toEqual([shorts, instagramReel])
    expect(filterByContentType(rows, "videos")).toEqual([youtubeVideo, facebookVideo])
    expect(filterByContentType(rows, "all")).toHaveLength(4)
  })

  it("formats large view totals in millions", () => {
    expect(formatCompactCount(6477051582)).toBe("6,477.1M")
  })
})
