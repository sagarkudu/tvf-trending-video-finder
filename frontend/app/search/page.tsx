"use client";
import { FormEvent, useState, useMemo } from "react";
import { Search, X } from "lucide-react";
import Link from "next/link";
import { VideoGallery } from "@/components/VideoGallery";
import { ContentTypeFilter } from "@/components/ContentTypeFilter";
import { api, Video } from "@/lib/api";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Video[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);
  const [contentType, setContentType] = useState<"all" | "reels" | "videos">("all");

  const submit = async (e?: FormEvent) => {
    e?.preventDefault();
    if (query.trim().length < 2) return;
    setLoading(true);
    setError("");
    setSearched(true);
    try {
      const response = await api.search(query.trim(), 50);
      setResults(response.videos || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Live search failed");
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  const clear = () => {
    setQuery("");
    setResults([]);
    setError("");
    setSearched(false);
  };

  const filtered = useMemo(() => {
    if (contentType === "all") return results;
    return results.filter(v => {
      const metadata = v.source_metadata || {};
      const mediaType = (metadata.media_type || metadata.media_product_type || "").toString().toUpperCase();
      const url = v.original_url.toLowerCase();

      if (contentType === "reels") {
          return mediaType === "REELS" || mediaType === "REEL" || mediaType === "SHORT" ||
                 metadata.content_type === "reel" || metadata.content_type === "short" ||
                 url.includes("/reel/") || url.includes("/reels/") || url.includes("/shorts/") || url.includes("fb.watch/");
        }
      if (contentType === "videos") {
        return mediaType === "VIDEO" ||
               url.includes("/watch") || url.includes("/videos/") || url.includes("/tv/");
      }
      return true;
    });
  }, [results, contentType]);

  return (
    <>
      <div className="page-header">
        <div>
          <div className="section-kicker">Live provider search</div>
          <h1 className="page-title">Search Videos</h1>
          <p className="page-description">Search connected discovery providers. No local mock dataset is used.</p>
        </div>
      </div>
      <form onSubmit={submit} className="search-form">
        <div className="search-input-wrapper">
          <Search className="search-icon" size={20} />
          <input
            type="search"
            className="search-input"
            placeholder="Search videos, creators, topics…"
            value={query}
            onChange={e => setQuery(e.target.value)}
            aria-label="Search videos"
          />
          {query && <button type="button" className="search-clear" onClick={clear} aria-label="Clear search"><X size={18} /></button>}
        </div>
        <button type="submit" className="primary-button" disabled={loading || query.trim().length < 2}>
          {loading ? "Searching…" : "Search live sources"}
        </button>
      </form>
      {error && <div className="empty-state" role="alert">{error}</div>}
      {loading && <div className="empty-state">Searching connected providers…</div>}
      {searched && !loading && !error && (
        <>
          <div className="section-heading">
            <div>
              <div className="section-kicker">Live results</div>
              <h2>{filtered.length} video{filtered.length === 1 ? "" : "s"} returned for “{query}”</h2>
            </div>
          </div>
          <ContentTypeFilter selected={contentType} onSelect={setContentType} />
          {filtered.length ? (
            <VideoGallery videos={filtered} autoPlay={false} showNavigation showIndicators pauseOnHover cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />
          ) : (
            <div className="empty-state">No live video results found. Try another query or verify provider access. <Link href="/trending">Browse trending</Link></div>
          )}
        </>
      )}
    </>
  );
}
