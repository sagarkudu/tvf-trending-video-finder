"use client";
import { useEffect, useMemo, useState } from "react";
import { VideoGallery } from "@/components/VideoGallery";
import { Video, api, resolveThumbnailUrl } from "@/lib/api";
import Link from "next/link";
import { ArrowLeft, RefreshCw } from "lucide-react";

export default function CategoriesPage(){
 const [videos,setVideos]=useState<Video[]>([]);const [selected,setSelected]=useState<string|null>(null);const [loading,setLoading]=useState(true);const [error,setError]=useState("");
 const load=async()=>{setLoading(true);setError("");try{const result=await api.getTrending(100);setVideos(result.videos||[]);}catch(e){setError(e instanceof Error?e.message:"Unable to load live categories");}finally{setLoading(false)}};
 useEffect(()=>{void load()},[]);
 const categories=useMemo(()=>Array.from(new Set(videos.map(v=>v.category).filter((v):v is string=>Boolean(v)))).map(name=>{const rows=videos.filter(v=>v.category===name);return{name,count:rows.length,views:rows.reduce((n,v)=>n+(v.verified_view_count||0),0),top:rows.slice().sort((a,b)=>(b.viral_score||0)-(a.viral_score||0))[0]};}).sort((a,b)=>b.count-a.count),[videos]);
 const label=(v:string)=>v.replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase());
 if(selected){const rows=videos.filter(v=>v.category===selected);return <><div className="page-header"><div><button className="secondary-button" onClick={()=>setSelected(null)}><ArrowLeft size={15}/> All categories</button><div className="section-kicker">Live category</div><h1 className="page-title">{label(selected)}</h1><p className="page-description">{rows.length} videos returned by connected sources</p></div></div><VideoGallery videos={rows} autoPlay={false}/></>}
 return <><div className="page-header"><div><div className="section-kicker">Live taxonomy</div><h1 className="page-title">Video Categories</h1><p className="page-description">Categories are derived from real provider results; no preloaded sample categories.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
 {error&&<div className="empty-state">{error}</div>}{loading?<div className="empty-state">Loading real category data…</div>:categories.length?<div className="categories-grid">{categories.map(cat=><button type="button" key={cat.name} className="category-card" onClick={()=>setSelected(cat.name)}><div className="category-card-header"><span className="category-tag">{label(cat.name)}</span><span className="category-count">{cat.count} videos</span></div>{cat.top&&<div className="category-top-video">{cat.top.thumbnail_url&&<img src={resolveThumbnailUrl(cat.top.thumbnail_url, cat.top.source_platform) || undefined} alt={cat.top.title} loading="lazy"/>}<div className="top-video-info"><h3>{cat.top.title}</h3><span className="top-video-meta">{cat.top.creator_name||cat.top.source_platform||"Source video"}</span></div></div>}<div className="category-stats"><span>{cat.views.toLocaleString()} known views</span></div></button>)}</div>:<div className="empty-state">No categorized videos have been discovered yet. <Link href="/trending">Run live discovery</Link></div>}
 </>;
}
