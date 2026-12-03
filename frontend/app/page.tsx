"use client";
import { useEffect, useState, useMemo } from "react";
import { Activity, ArrowRight, Cable, Flame, Play, RefreshCw, Search, ShieldCheck, Sparkles, Zap } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { ContentTypeFilter } from "@/components/ContentTypeFilter";
import { api, Video, AIInsight, ProviderStatus } from "@/lib/api";
import Link from "next/link";

export default function HomePage() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [insights, setInsights] = useState<AIInsight[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [sources, setSources] = useState<Record<string, ProviderStatus>>({});
  const [category, setCategory] = useState("all");
  const [contentType, setContentType] = useState<"all" | "reels" | "videos">("all");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [workflowBusy, setWorkflowBusy] = useState(false);
  const [agentInsights, setAgentInsights] = useState<string[]>([]);

  const runWorkflow = async () => {
    setWorkflowBusy(true); setError("");
    try { const result = await api.runWorkflow(); setVideos(result.data.videos || []); setAgentInsights(result.data.insights || []); if (!result.success) setError(result.message); }
    catch (e) { setError(e instanceof Error ? e.message : "AI workflow could not complete"); }
    finally { setWorkflowBusy(false); }
  };
  const load = async (forceRefresh = false) => {
    setLoading(true); setError("");
    try {
      const [feed, cats, insightRows, providerRows] = await Promise.all([api.getTrending(30, forceRefresh), api.getCategories(), api.getInsights(), api.getSources()]);
      setVideos(feed.videos || []); setCategories(cats || []); setInsights(insightRows || []); setSources(providerRows || {});
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load live discovery data"); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, []);

  const filteredVideos = useMemo(() => {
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
          return mediaType === "REELS" || mediaType === "REEL" ||
                 url.includes("/reel/") || url.includes("/reels/") || url.includes("fb.watch/");
        }
        if (contentType === "videos") {
          return mediaType === "VIDEO" ||
                 url.includes("/watch") || url.includes("/videos/") || url.includes("/tv/");
        }
        return true;
      });
    }
    return result;
  }, [videos, category, contentType]);

  const providerList = Object.entries(sources);
  const configuredCount = providerList.filter(([, source]) => source.configured).length;
  return <>
    <section className="home-hero">
      <div className="hero-copy">
        <span className="eyebrow"><Sparkles size={13} /> AI-powered video intelligence</span>
        <h1>Spot the next<br /><span className="gradient-text">viral moment.</span></h1>
        <p>Discover emerging videos across connected platforms, compare source signals and turn live content into actionable insights.</p>
        <div className="hero-actions">
          <Link href="/trending" className="primary-button">Explore trending <ArrowRight size={16}/></Link>
          <Link href="/search" className="secondary-button"><Search size={15}/> Search videos</Link>
        </div>
        <div className="hero-footnote"><ShieldCheck size={14}/> Live provider data only · No fabricated engagement metrics</div>
      </div>
      <div className="hero-panel">
        <div className="hero-panel-top"><span className="live-indicator"/> DISCOVERY OVERVIEW <span className="hero-panel-label">LIVE</span></div>
        <div className="hero-panel-metric"><span>Videos discovered</span><strong>{loading ? "—" : filteredVideos.length.toLocaleString()}</strong></div>
        <div className="hero-panel-track"><span style={{width: `${Math.min(filteredVideos.length * 3, 100)}%`}}/></div>
        <div className="hero-panel-grid">
          <div><strong>{loading ? "—" : configuredCount}</strong><span>Configured sources</span></div>
          <div><strong>{loading ? "—" : insights.length}</strong><span>AI insights</span></div>
        </div>
        <div className="hero-panel-bottom"><span><Activity size={14}/> Source health</span><span>{loading ? "Checking…" : `${providerList.length} integrations checked`}</span></div>
      </div>
    </section>

    <section className="dashboard-stats">
      <Stat Icon={Play} value={String(filteredVideos.length)} label="Videos discovered" />
      <Stat Icon={Zap} value={String(filteredVideos.filter(v => (v.viral_score || 0) >= 70).length)} label="High-signal videos" />
      <Stat Icon={Cable} value={`${configuredCount}/${providerList.length || 0}`} label="Sources configured" />
      <Stat Icon={Activity} value={String(insights.length)} label="Stored insights" />
    </section>

    <div className="section-heading">
      <div>
        <div className="section-kicker">Discovery feed</div>
        <h2>Trending right now</h2>
        <p>Saved results from your configured providers · Refresh to fetch new content</p>
      </div>
      <div className="heading-actions">
        <button className="secondary-button" onClick={() => void load(true)} disabled={loading}>
          <RefreshCw size={14} /> {loading ? "Loading…" : "Fetch latest"}
        </button>
        <Link href="/trending" className="text-link">View all <ArrowRight size={14} /></Link>
      </div>
    </div>
    {error && <div className="empty-state" role="alert">{error}. Check backend availability and provider credentials.</div>}
    {loading ? <div className="empty-state">Fetching live video data…</div> : <>
      {categories.length > 0 && <CategoryFilter categories={["all", ...categories]} selected={category} onSelect={setCategory} />}
      <ContentTypeFilter selected={contentType} onSelect={setContentType} />
      <VideoGallery videos={filteredVideos} autoPlay={false} cardsToShow={{ desktop: 3, tablet: 2, mobile: 1 }} />
    </>}

    <div className="section-heading"><div><div className="section-kicker">Connected platforms</div><h2>Discovery sources</h2><p>See which integrations are ready and what access they support</p></div><Link href="/sources" className="text-link">Manage sources <ArrowRight size={14}/></Link></div>
    {providerList.length > 0 ? <div className="source-preview-grid">{providerList.slice(0, 4).map(([key, source]) => <article className="source-preview" key={key}><div className="source-preview-icon"><Cable size={17}/></div><div className="source-preview-copy"><strong>{source.display_name || key}</strong><span className={source.configured ? "source-state-ready" : "source-state-muted"}>{source.configured ? "Credentials configured" : "Setup required"}</span></div><span className={`status-dot ${source.configured ? "ready" : "idle"}`}/></article>)}</div> : <div className="empty-state">Source status is not available yet.</div>}

    <div className="workflow-banner"><div className="workflow-icon"><Sparkles size={20}/></div><div><strong>Go deeper with AI analysis</strong><p>Run the multi-agent workflow to classify, verify and analyze newly discovered videos.</p></div><button className="primary-button" onClick={() => void runWorkflow()} disabled={workflowBusy}>{workflowBusy ? "Running agents…" : "Run AI workflow"}<ArrowRight size={15}/></button></div>
    {agentInsights.length > 0 && <><div className="section-heading"><div><div className="section-kicker">Latest workflow output</div><h2>Agent analysis</h2></div></div><div className="insight-grid">{agentInsights.map((item, index) => <article className="insight-card" key={index}><p>{item}</p></article>)}</div></>}
    <div className="section-heading"><div><div className="section-kicker">Persisted analysis</div><h2>Latest AI insights</h2></div></div>
    {insights.length ? <div className="insight-grid">{insights.map(i => <article className="insight-card" key={i.id}><h3>{i.title}</h3><p>{i.content}</p><div className="confidence">{Math.round(i.confidence * 100)}% confidence</div></article>)}</div> : <p className="empty-state">No insights have been generated from live data yet.</p>}
  </>;
}
function Stat({Icon,value,label}:{Icon:LucideIcon;value:string;label:string}) { return <div className="stat-card"><div className="stat-icon"><Icon size={18}/></div><div><div className="stat-value">{value}</div><div className="stat-label">{label}</div></div></div>; }
