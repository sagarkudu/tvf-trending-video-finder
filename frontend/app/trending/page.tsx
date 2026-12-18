"use client";
import { useEffect, useState, useMemo } from "react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { ContentTypeFilter } from "@/components/ContentTypeFilter";
import { api, Video } from "@/lib/api";
import { RefreshCw, CalendarRange } from "lucide-react";
import { filterByContentType, formatCompactCount } from "@/lib/content-type";

export default function TrendingPage() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [category, setCategory] = useState("all");
  const [contentType, setContentType] = useState<"all" | "reels" | "videos">("all");
  const [period, setPeriod] = useState("7d");
  const [startDate, setStartDate] = useState(() => new Date(Date.now() - 6 * 86400000).toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async (forceRefresh = false) => {
    setLoading(true);
    setError("");
    try {
      if (forceRefresh) await api.getTrending(60, true);
      const [archive, cats] = await Promise.all([
        api.getTrendingArchive(period, period === "custom" ? startDate : undefined, period === "custom" ? endDate : undefined),
        api.getCategories(),
      ]);
      setVideos(archive.items || []);
      setCategories(cats || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not fetch historical trending videos");
      setVideos([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (period === "custom" && (!startDate || !endDate || startDate > endDate)) return;
    void load();
  }, [period, startDate, endDate]);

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
          <div className="section-kicker">Historical archive · 365-day retention</div>
          <h1 className="page-title">Trending Videos</h1>
          <p className="page-description">Explore videos captured in daily trending rankings. Filter by date range to analyze what was trending over time.</p>
        </div>
        <button className="secondary-button" onClick={() => void load(true)} disabled={loading}>
          <RefreshCw size={15} /> Refresh
        </button>
      </div>
      {categories.length > 0 && <CategoryFilter categories={["all", ...categories]} selected={category} onSelect={setCategory} />}
      <div className="archive-filter-bar">
        <div className="archive-filter-label"><CalendarRange size={16} /> Historical archive</div>
        <select className="archive-select" aria-label="Trending date range" value={period} onChange={e => setPeriod(e.target.value)}>
          <option value="7d">Last 7 days</option>
          <option value="14d">Last 2 weeks</option>
          <option value="30d">Last month (30 days)</option>
          <option value="365d">Last year (365 days)</option>
          <option value="custom">Custom date range</option>
        </select>
        {period === "custom" && <div className="archive-custom-range">
          <label>From <input className="archive-date" type="date" value={startDate} max={endDate || undefined} onChange={e => setStartDate(e.target.value)} /></label>
          <label>To <input className="archive-date" type="date" value={endDate} min={startDate || undefined} onChange={e => setEndDate(e.target.value)} /></label>
        </div>}
      </div>
      <ContentTypeFilter selected={contentType} onSelect={setContentType} />
      <div className="stats-summary">
        <div className="stat-item"><span className="stat-value">{filtered.length}</span><span className="stat-label">Videos in selected period</span></div>
        <div className="stat-item"><span className="stat-value">{formatCompactCount(totalViews)}</span><span className="stat-label">Known views</span></div>
        <div className="stat-item"><span className="stat-value">{filtered.filter(v => v.verification_confidence >= 0.75).length}</span><span className="stat-label">Source-backed</span></div>
      </div>
      {error && <div className="empty-state" role="alert">{error}</div>}
      {loading ? <div className="empty-state">Loading historical trending archive…</div> : filtered.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">📭</div>
          <strong>No historical ranking records for this period</strong>
          <p>The archive shows videos captured in daily trending rankings. Historical records begin accumulating as the scheduled discovery and ranking jobs run.</p>
        </div>
      ) : (
        <VideoGallery videos={filtered} autoPlay={false} showNavigation showIndicators pauseOnHover cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />
      )}
    </>
  );
}
