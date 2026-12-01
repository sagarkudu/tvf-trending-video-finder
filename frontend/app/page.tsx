"use client";
import { useEffect, useState } from "react";
import { Activity, Flame, Play, Zap, RefreshCw } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { api, Video, AIInsight } from "@/lib/api";
import Link from "next/link";

export default function HomePage() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [insights, setInsights] = useState<AIInsight[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [category, setCategory] = useState("all");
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
  const load = async () => {
    setLoading(true); setError("");
    try {
      const feed = await api.getTrending();
      setVideos(feed.videos || []);
      const [cats, insightRows] = await Promise.all([api.getCategories(), api.getInsights()]);
      setCategories(cats || []); setInsights(insightRows || []);
    } catch (e) { setError(e instanceof Error ? e.message : "Unable to load live discovery data"); }
    finally { setLoading(false); }
  };
  useEffect(() => { void load(); }, []);
  const visible = category === "all" ? videos : videos.filter(v => v.category === category);
  return <>
    <section className="hero">
      <span className="eyebrow"><Flame size={13} /> Live discovery from connected sources</span>
      <h1>Discover what&apos;s <span className="gradient-text">going viral.</span></h1>
      <p>Explore videos returned by live discovery providers. Engagement metrics are shown only when supplied by the source platform.</p>
      <div className="stats-grid">
        <Stat Icon={Play} value={String(videos.length)} label="Live videos" />
        <Stat Icon={Zap} value={String(videos.filter(v => (v.viral_score || 0) >= 70).length)} label="High signal score" />
        <Stat Icon={Activity} value={String(insights.length)} label="Stored insights" />
      </div>
      <div className="page-actions"><button className="secondary-button" onClick={() => void load()} disabled={loading}><RefreshCw size={15}/> Refresh live data</button><button className="primary-button" onClick={() => void runWorkflow()} disabled={workflowBusy}>{workflowBusy ? "Running 8 agents…" : "Run 8-agent AI workflow"}</button></div>
    </section>
    <div className="section-heading"><div><div className="section-kicker">Live provider results</div><h2>Trending videos</h2><p>Fresh results from configured discovery sources</p></div><Link href="/search" className="secondary-button">Search live sources</Link></div>
    {error && <div className="empty-state" role="alert">{error}. Check that the backend is running and provider credentials are configured.</div>}
    {loading ? <div className="empty-state">Fetching live video data…</div> : <>
      {categories.length > 0 && <CategoryFilter categories={["all", ...categories]} selected={category} onSelect={setCategory} />}
      <VideoGallery videos={visible} />
    </>}
    {agentInsights.length > 0 && <><div className="section-heading"><div><div className="section-kicker">Latest workflow output</div><h2>Agent analysis</h2></div></div><div className="insight-grid">{agentInsights.map((item, index) => <article className="insight-card" key={index}><p>{item}</p></article>)}</div></>}
    <div className="section-heading"><div><div className="section-kicker">Persisted analysis</div><h2>Latest AI insights</h2></div></div>
    {insights.length ? <div className="insight-grid">{insights.map(i => <article className="insight-card" key={i.id}><h3>{i.title}</h3><p>{i.content}</p><div className="confidence">{Math.round(i.confidence * 100)}% confidence</div></article>)}</div> : <p className="empty-state">No insights have been generated from live data yet.</p>}
  </>;
}
function Stat({Icon,value,label}:{Icon:LucideIcon;value:string;label:string}) { return <div className="stat-card"><div className="stat-icon"><Icon size={18}/></div><div><div className="stat-value">{value}</div><div className="stat-label">{label}</div></div></div>; }
