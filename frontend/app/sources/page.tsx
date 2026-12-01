"use client";
import { useEffect, useState } from "react";
import { api, ProviderStatus } from "@/lib/api";
import { RefreshCw, Wifi } from "lucide-react";
type TestResult = {success: boolean; count: number; error?: string | null};
export default function SourcesPage(){
 const [sources,setSources]=useState<Record<string,ProviderStatus>>({});
 const [tests,setTests]=useState<Record<string,TestResult>>({});
 const [testing,setTesting]=useState<string|null>(null);
 const [loading,setLoading]=useState(true);const [error,setError]=useState("");
 const load=async()=>{setLoading(true);setError("");try{setSources(await api.getSources())}catch(e){setError(e instanceof Error?e.message:"Unable to load source status")}finally{setLoading(false)}};
 const test=async(name:string)=>{setTesting(name);try{const result=await api.testProvider(name);const provider=result.source_results[name];setTests(current=>({...current,[name]:provider||{success:false,count:0,error:"Provider status was not returned"}}));}catch(e){setTests(current=>({...current,[name]:{success:false,count:0,error:e instanceof Error?e.message:"Connection test failed"}}));}finally{setTesting(null)}};
 useEffect(()=>{void load()},[]);
 return <><div className="page-header"><div><div className="section-kicker">Integrations</div><h1 className="page-title">Discovery Sources</h1><p className="page-description">Credential status and live API checks. A configured provider is not necessarily approved by Google or Meta.</p></div><button className="secondary-button" onClick={()=>void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button></div>
 {error&&<div className="empty-state">{error}</div>}{loading?<div className="empty-state">Checking providers…</div>:<div className="insight-grid">{Object.entries(sources).map(([key,p])=><article className="insight-card" key={key}><h3>{p.display_name||key}</h3><p>Configuration: <strong>{p.connection_state||"unknown"}</strong></p><p>{p.configured?"Required credentials are present.":`Required: ${p.required_configuration||"provider credentials"}`}</p><p>Active: {p.is_active?"Yes":"No"} · Consecutive errors: {p.error_count}</p>
 <button className="secondary-button" onClick={()=>void test(key)} disabled={!p.configured||testing!==null}><Wifi size={14}/>{testing===key?"Testing…":"Test live connection"}</button>
 {tests[key]&&<p className={tests[key].success?"connection-success":"connection-error"}>{tests[key].success?`Connected: ${tests[key].count} real result(s) returned`:tests[key].error||"No results returned"}</p>}
 </article>)}</div>}</>;
}
