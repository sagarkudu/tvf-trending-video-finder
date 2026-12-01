"use client";
import { useEffect, useState } from "react";
import { Activity, Brain, RefreshCw } from "lucide-react";
import { api, AIInsight } from "@/lib/api";

export default function InsightsPage(){
 const [insights,setInsights]=useState<AIInsight[]>([]);const [loading,setLoading]=useState(true);const [error,setError]=useState("");
 const load=async()=>{setLoading(true);setError("");try{setInsights(await api.getInsights())}catch(e){setError(e instanceof Error?e.message:"Unable to load insights")}finally{setLoading(false)}};
 useEffect(()=>{void load()},[]);
 return <><div className="page-header"><div><div className="section-kicker">AI Intelligence</div><h1 className="page-title">Viral Video Insights</h1><p className="page-description">Only persisted analysis generated from discovered video records is shown.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
 {error&&<div className="empty-state" role="alert">{error}</div>}{loading?<div className="empty-state">Loading persisted insights…</div>:insights.length?<div className="insights-list">{insights.map(item=><article key={item.id} className="insight-detail-card"><div className="insight-header"><span className="insight-type-badge"><Brain size={14}/>{(item.insight_type||"analysis").replace(/_/g," ")}</span><span className="insight-confidence"><Activity size={12}/>{Math.round(item.confidence*100)}% confidence</span></div><h3 className="insight-title">{item.title}</h3><p className="insight-content">{item.content}</p>{item.created_at&&<div className="insight-time">{new Date(item.created_at).toLocaleString()}</div>}</article>)}</div>:<div className="empty-state">No AI insights have been generated yet. Run discovery and the analysis workflow to populate this page.</div>}
 </>;
}
