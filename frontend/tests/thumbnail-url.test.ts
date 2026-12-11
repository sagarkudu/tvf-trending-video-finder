import { resolveThumbnailUrl } from "@/lib/api"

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
