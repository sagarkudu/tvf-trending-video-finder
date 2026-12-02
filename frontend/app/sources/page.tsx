"use client";
import { useEffect, useState } from "react";
import { api, ProviderStatus } from "@/lib/api";
import { Activity, AlertCircle, CheckCircle2, ExternalLink, Info, RefreshCw, ShieldCheck, Wifi } from "lucide-react";
type TestResult = {success: boolean; count: number; error?: string | null};
const stateLabels: Record<string, string> = {
  configured: "Configured", credentials_missing: "Credentials missing", no_public_targets: "No public targets",
  permission_error: "Permission error", auth_error: "Authentication error", target_error: "Invalid Page target",
  connection_error: "Connection error", no_results: "No videos returned"
};
const sourceDescriptions: Record<string, string> = {
  youtube: "Search and retrieve public videos using the YouTube Data API.",
  instagram: "Discover public hashtag media available to an authorized Instagram Professional account.",
  facebook: "Read eligible video attachments from approved third-party Facebook Page feeds. Reels are not readable through the Page VideoReels edge.",
  reddit: "Find video posts and discussions from configured communities.",
  search_engine: "Find publicly indexed video pages across supported websites.",
  web_indexer: "Index publicly accessible web pages for video discovery.",
  rss_feed: "Collect new video links from configured RSS and channel feeds.",
  media_news: "Discover video stories and media coverage from news sources."
};
export default function SourcesPage(){
 const [sources,setSources]=useState<Record<string,ProviderStatus>>({});
 const [tests,setTests]=useState<Record<string,TestResult>>({});
 const [testing,setTesting]=useState<string|null>(null);
 const [loading,setLoading]=useState(true);const [error,setError]=useState("");
 const load=async()=>{setLoading(true);setError("");try{setSources(await api.getSources())}catch(e){setError(e instanceof Error?e.message:"Unable to load source status")}finally{setLoading(false)}};
 const test=async(name:string)=>{setTesting(name);try{const result=await api.testProvider(name);const provider=result.source_results[name];setTests(current=>({...current,[name]:provider||{success:false,count:0,error:"Provider status was not returned"}}));}catch(e){setTests(current=>({...current,[name]:{success:false,count:0,error:e instanceof Error?e.message:"Connection test failed"}}));}finally{setTesting(null)}};
 useEffect(()=>{void load()},[]);
 const rows=Object.entries(sources);const ready=rows.filter(([,p])=>p.configured).length;const active=rows.filter(([,p])=>p.is_active).length;
 return <>
  <div className="sources-hero"><div><div className="section-kicker">Platform integrations</div><h1 className="page-title">Discovery sources</h1><p className="page-description">Monitor credentials, test live access and understand each platform&apos;s discovery coverage.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh status</button></div>
  <div className="source-summary"><div><span>Configured</span><strong>{loading?"—":`${ready} / ${rows.length}`}</strong><small>Credentials present</small></div><div><span>Active</span><strong>{loading?"—":active}</strong><small>Enabled integrations</small></div><div><span>Needs setup</span><strong>{loading?"—":rows.length-ready}</strong><small>Missing configuration</small></div></div>
  <div className="sources-section-title"><div><h2>Connected providers</h2><p>Configuration status does not guarantee platform permission or returned results.</p></div></div>
  {error&&<div className="empty-state" role="alert">{error}</div>}
  {loading?<div className="empty-state">Checking provider configuration…</div>:<div className="sources-grid">{rows.map(([key,p])=>{
    const result=tests[key];const isReady=Boolean(p.configured);const state=p.connection_state||"unknown";
    const label=stateLabels[state]||(isReady?"Configured":"Setup required");
    const badgeClass=isReady?"configured":state.includes("error")?"failure":"missing";
    return <article className="provider-card" key={key}>
      <div className="provider-card-top"><div className="provider-brand-icon">{key.slice(0,1).toUpperCase()}</div><span className={`provider-badge ${badgeClass}`}><span className="status-dot"/>{label}</span></div>
      <h3>{p.display_name||key}</h3><p className="provider-description">{sourceDescriptions[key]||"Live content discovery through this provider."}</p>
      <div className="provider-facts"><div><span>Provider state</span><strong>{label}</strong></div><div><span>Enabled</span><strong>{p.is_active?"Yes":"No"}</strong></div><div><span>Recent errors</span><strong>{p.error_count}</strong></div></div>
      {key==="facebook"&&<div className="provider-note facebook-note"><div className="provider-note-title"><Info size={15}/> Facebook access scope</div><p>{p.limitation||"Facebook discovery is limited to accessible Page content. There is no global Graph API trending feed."}</p><div className="provider-facts compact"><div><span>Public Page targets</span><strong>{p.target_count??0}</strong></div><div><span>Own Pages excluded</span><strong>{p.excluded_own_page_count??0}</strong></div><div><span>Reels discovery</span><strong>{p.reels_discovery_supported ? "Available" : "Not exposed by API"}</strong></div></div><p className="provider-setup">Set <code>FACEBOOK_PUBLIC_PAGE_IDS</code> to comma-separated third-party Page IDs approved for your Meta app. Your own Page IDs are always excluded. The provider can return eligible video attachments from Page feeds; Facebook Reels are not exposed as a readable public discovery edge.</p></div>}
      {!isReady&&<div className={`provider-setup-block ${state.includes("error")?"provider-error":""}`}><AlertCircle size={15}/><span>{state==="no_public_targets"?"Access token is loaded. Add approved third-party Page IDs to FACEBOOK_PUBLIC_PAGE_IDS.":`Required: ${p.required_configuration||"provider configuration"}`}</span></div>}
      {key==="facebook"&&p.last_error_message&&<div className="facebook-last-error"><strong>Latest Meta API diagnostic</strong><span>{p.last_error_code ? `Code ${p.last_error_code}${p.last_error_type ? ` · ${p.last_error_type}` : ""}` : (p.last_error_type || "Provider diagnostic")}</span><p>{p.last_error_message}</p></div>}
      <div className="provider-card-footer"><button className="secondary-button" onClick={()=>void test(key)} disabled={!isReady||testing!==null||!p.is_active}><Wifi size={14}/>{testing===key?"Testing connection…":"Test live discovery"}</button>{result&&<div className={`test-result ${result.success?"success":"failure"}`}>{result.success?<CheckCircle2 size={15}/>:<AlertCircle size={15}/>}<span>{result.success?`${result.count} real result(s) returned`:result.error||"No results returned"}</span></div>}</div>
    </article>;
  })}</div>}
  <div className="sources-footnote"><ShieldCheck size={16}/><p><strong>Important:</strong> API credentials only establish authentication. Platform permissions, account type, app review and API product access determine which public content can actually be discovered. The app reports returned data rather than generating placeholder results.</p></div>
 </>;
}
