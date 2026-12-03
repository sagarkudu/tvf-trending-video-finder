import type { Video } from "./api"

export type ContentType = "reel" | "video" | "unknown"

/** One canonical classifier shared by Home, Trending and card badges. */
export function getContentType(video: Pick<Video, "source_metadata" | "original_url">): ContentType {
  const metadata = video.source_metadata || {}
  const normalize = (value: unknown) => String(value ?? "").trim().toLowerCase().replace(/[\s-]+/g, "_")
  const explicit = [metadata.content_type, metadata.media_type, metadata.media_product_type, metadata.creative_type]
    .map(normalize).filter(Boolean)

  // Explicit short-form signals take precedence over generic VIDEO media types.
  if (explicit.some(value => ["reel", "reels", "short", "shorts", "instagram_reel", "facebook_reel"].includes(value))) return "reel"
  if (metadata.is_short === true || metadata.is_reel === true) return "reel"

  const rawUrl = String(video.original_url || "")
  let url = rawUrl.toLowerCase()
  try { const parsed = new URL(rawUrl); url = `${parsed.hostname.toLowerCase()}${parsed.pathname.toLowerCase()}` } catch { /* keep raw URL */ }

  if (/instagram\.com\/(reel|reels)\//.test(url) || /facebook\.com\/(reel|reels)\//.test(url) || /youtube\.com\/shorts\//.test(url)) return "reel"

  // fb.watch is a generic video redirect and is not sufficient evidence of a Reel.
  if (explicit.some(value => ["video", "videos", "video_post", "video_pin", "video_clip", "vod"].includes(value))) return "video"
  if (metadata.is_video === true || metadata.is_native_reddit_video === true) return "video"
  if (/youtube\.com\/watch(?:\?|$)/.test(url) || /youtu\.be\//.test(url) ||
      /facebook\.com\/.*\/videos\//.test(url) || /facebook\.com\/watch\//.test(url) ||
      /instagram\.com\/tv\//.test(url) || /vimeo\.com\//.test(url) ||
      /dailymotion\.com\/video\//.test(url) || /reddit\.com\/.*\/comments\//.test(url) ||
      /x\.com\/.*\/status\//.test(url) || /twitter\.com\/.*\/status\//.test(url)) return "video"

  // Instagram's media_type=VIDEO is ambiguous: it can represent a Reel or a feed video.
  // Discovery providers only persist video candidates; if no short-form signal exists,
  // keep the item in Videos rather than making it disappear from both filtered views.
  return "video"
}

export function filterByContentType<T extends Pick<Video, "source_metadata" | "original_url">>(videos: T[], selected: "all" | "reels" | "videos"): T[] {
  if (selected === "all") return videos
  const expected = selected === "reels" ? "reel" : "video"
  return videos.filter(video => getContentType(video) === expected)
}

export function formatCompactCount(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "Not available"
  if (value >= 1_000_000) return `${(value / 1_000_000).toLocaleString("en", { maximumFractionDigits: 1 })}M`
  if (value >= 1_000) return `${(value / 1_000).toLocaleString("en", { maximumFractionDigits: 1 })}K`
  return Math.round(value).toLocaleString("en")
}
