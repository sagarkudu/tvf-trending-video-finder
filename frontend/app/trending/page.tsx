"use client";
import { useEffect, useState } from "react";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
import { api, Video } from "@/lib/api";
import { RefreshCw } from "lucide-react";

export default function TrendingPage() {
  const [videos,setVideos] = useState<Video[]>([]); const [categories,setCategories] = useState<string[]>([]);
  const [category,setCategory] = useState("all"); const [loading,setLoading] = useState(true); const [error,setError] = useState("");
  const load = async () => { setLoading(true); setError(""); try { const [feed,cats]=await Promise.all([api.getTrending(50),api.getCategories()]); setVideos(feed.videos||[]); setCategories(cats||[]); } catch(e){setError(e instanceof Error?e.message:"Could not fetch live videos");} finally{setLoading(false);} };
  useEffect(()=>{void load()},[]);
  const filtered=category==="all"?videos:videos.filter(v=>v.category===category);
  const totalViews=filtered.reduce((s,v)=>s+(v.verified_view_count||0),0);
  return <>
    <div className="page-header"><div><div className="section-kicker">Live discovery</div><h1 className="page-title">Trending Videos</h1><p className="page-description">Results fetched from active provider APIs and feeds. Unknown metrics are not fabricated.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
    {categories.length>0&&<CategoryFilter categories={["all",...categories]} selected={category} onSelect={setCategory}/>}
    <div className="stats-summary"><div className="stat-item"><span className="stat-value">{filtered.length}</span><span className="stat-label">Videos returned</span></div><div className="stat-item"><span className="stat-value">{totalViews.toLocaleString()}</span><span className="stat-label">Known views</span></div><div className="stat-item"><span className="stat-value">{filtered.filter(v=>v.verification_confidence>=0.75).length}</span><span className="stat-label">Source-backed</span></div></div>
    {error&&<div className="empty-state" role="alert">{error}</div>}{loading?<div className="empty-state">Loading live provider results…</div>:<VideoGallery videos={filtered} autoPlay={false} showNavigation showIndicators pauseOnHover cardsToShow={{desktop:3,tablet:2,mobile:1}}/>}
  </>;
}
