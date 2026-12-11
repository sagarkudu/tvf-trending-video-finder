"use client";
import { useEffect, useState, useMemo } from "react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { ContentTypeFilter } from "@/components/ContentTypeFilter";
import { api, Video } from "@/lib/api";
import { RefreshCw } from "lucide-react";
import { filterByContentType, formatCompactCount } from "@/lib/content-type";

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
      const [feed, cats] = await Promise.all([api.getTrending(60, forceRefresh), api.getCategories()]);
      setVideos(feed.videos || []);
      setCategories(cats || []);
      if (feed.persistence && !feed.persistence.success) {
        setError(`Discovery results could not be saved to the database: ${feed.persistence.error || "unknown database error"}. Showing previously saved results`);
      }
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
    result = filterByContentType(result, contentType);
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
        <div className="stat-item"><span className="stat-value">{formatCompactCount(totalViews)}</span><span className="stat-label">Known views</span></div>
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
