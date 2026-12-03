"use client";
import { useEffect, useState, useMemo } from "react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { ContentTypeFilter } from "@/components/ContentTypeFilter";
import { api, Video } from "@/lib/api";
import { RefreshCw } from "lucide-react";

export default function TrendingPage() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [category, setCategory] = useState("all");
  const [contentType, setContentType] = useState<"all" | "reels" | "videos">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async (forceRefresh = false) => {
    setLoading(true);
    setError("");
    try {
      const [feed, cats] = await Promise.all([api.getTrending(50, forceRefresh), api.getCategories()]);
      setVideos(feed.videos || []);
      setCategories(cats || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not fetch live videos");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { void load() }, []);

  const filtered = useMemo(() => {
    let result = videos;
    if (category !== "all") {
      result = result.filter(v => v.category === category);
    }
    if (contentType !== "all") {
      result = result.filter(v => {
        const metadata = v.source_metadata || {};
        const mediaType = (metadata.media_type || metadata.media_product_type || "").toString().toUpperCase();
        const url = v.original_url.toLowerCase();

        if (contentType === "reels") {
          return mediaType === "REELS" || mediaType === "REEL" || mediaType === "SHORT" ||
                 metadata.content_type === "reel" || metadata.content_type === "short" ||
                 url.includes("/reel/") || url.includes("/reels/") || url.includes("/shorts/") || url.includes("fb.watch/");
        }
        if (contentType === "videos") {
          return mediaType === "VIDEO" || mediaType === "VIDEO_POST" || mediaType === "VIDEO_PIN" ||
                 ["youtube","instagram","facebook","x","twitter","reddit","dailymotion","vimeo","pinterest","linkedin"].includes((v.source_platform||"").toLowerCase()) ||
                 url.includes("/watch") || url.includes("/videos/") || url.includes("/tv/") || url.includes("/status/") || url.includes("/pin/");
        }
        return true;
      });
    }
    return result;
  }, [videos, category, contentType]);

  const totalViews = filtered.reduce((s, v) => s + (v.verified_view_count || 0), 0);

  return (
    <>
      <div className="page-header">
        <div>
          <div className="section-kicker">Live discovery</div>
          <h1 className="page-title">Trending Videos</h1>
          <p className="page-description">Results fetched from active provider APIs and feeds. Unknown metrics are not fabricated.</p>
        </div>
        <button className="secondary-button" onClick={() => void load(true)} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {categories.length > 0 && <CategoryFilter categories={["all", ...categories]} selected={category} onSelect={setCategory} />}
      <ContentTypeFilter selected={contentType} onSelect={setContentType} />
      <div className="stats-summary">
        <div className="stat-item"><span className="stat-value">{filtered.length}</span><span className="stat-label">Videos returned</span></div>
        <div className="stat-item"><span className="stat-value">{totalViews.toLocaleString()}</span><span className="stat-label">Known views</span></div>
        <div className="stat-item"><span className="stat-value">{filtered.filter(v => v.verification_confidence >= 0.75).length}</span><span className="stat-label">Source-backed</span></div>
      </div>
      {error && <div className="empty-state" role="alert">{error}</div>}
      {loading ? <div className="empty-state">Loading live provider results…</div> : filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">📭</div>
          <strong>No videos available</strong>
          <p>Try refreshing or check provider configuration. Facebook and Instagram indexed search may require alternate integration methods.</p>
        </div>
      ) : (
        <VideoGallery videos={filtered} autoPlay={false} showNavigation showIndicators pauseOnHover cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />
      )}
    </>
  );
}
