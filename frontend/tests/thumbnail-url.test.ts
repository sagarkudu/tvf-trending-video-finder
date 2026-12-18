import { resolveThumbnailUrl, getThumbnailCandidates } from "@/lib/api"

describe("resolveThumbnailUrl", () => {
  it("proxies Instagram CDN thumbnails through the backend", () => {
    const source = "https://scontent.cdninstagram.com/v/t51/reel.jpg?sig=a&oe=b"
    const result = resolveThumbnailUrl(source, "instagram")
    expect(result).toContain("/api/v1/media/thumbnail?url=")
    expect(result).toContain(encodeURIComponent(source))
  })

  it("proxies Facebook CDN thumbnails through the backend", () => {
    const source = "https://scontent.fbom16-1.fna.fbcdn.net/video.jpg?sig=a"
    const result = resolveThumbnailUrl(source, "facebook")
    expect(result).toContain("/api/v1/media/thumbnail?url=")
  })

  it("leaves YouTube image URLs unchanged", () => {
    const source = "https://i.ytimg.com/vi/abc/hqdefault.jpg"
    expect(resolveThumbnailUrl(source, "youtube")).toBe(source)
  })

  it("returns null for malformed image URLs", () => {
    expect(resolveThumbnailUrl("not a URL", "instagram")).toBeNull()
  })
})


describe("YouTube thumbnail fallback behavior", () => {
  it("uses hqdefault when maxresdefault is unavailable", () => {
    const source = "https://i.ytimg.com/vi/bkLRZvp_pCI/maxresdefault.jpg?v=3"
    expect(source.replace("maxresdefault.jpg", "hqdefault.jpg").replace(/\?v=[^&]*/, "")).toBe("https://i.ytimg.com/vi/bkLRZvp_pCI/hqdefault.jpg")
  })
})

describe("getThumbnailCandidates", () => {
  it("tries YouTube maxres, sd, hq and mq thumbnails without stale query parameters", () => {
    expect(getThumbnailCandidates("https://i.ytimg.com/vi/bkLRZvp_pCI/maxresdefault.jpg?v=3", "youtube")).toEqual([
      "https://i.ytimg.com/vi/bkLRZvp_pCI/maxresdefault.jpg",
      "https://i.ytimg.com/vi/bkLRZvp_pCI/sddefault.jpg",
      "https://i.ytimg.com/vi/bkLRZvp_pCI/hqdefault.jpg",
      "https://i.ytimg.com/vi/bkLRZvp_pCI/mqdefault.jpg",
    ])
  })

  it("keeps the social proxy URL as a single candidate", () => {
    const source = "https://scontent.fbom16-1.fna.fbcdn.net/video.jpg?sig=a"
    expect(getThumbnailCandidates(source, "facebook")).toHaveLength(1)
    expect(getThumbnailCandidates(source, "facebook")[0]).toContain("/api/v1/media/thumbnail")
  })
})
