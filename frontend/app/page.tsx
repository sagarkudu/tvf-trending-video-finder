"use client"
import { useState } from 'react'
import { Activity, Flame, Play, Zap } from 'lucide-react'
import { VideoGallery } from '@/components/VideoGallery'
import { CategoryFilter } from '@/components/CategoryFilter'
import { MOCK_VIDEOS, MOCK_INSIGHTS, MOCK_CATEGORIES } from '@/lib/mock-data'
export default function HomePage(){
 const [category,setCategory]=useState('all')
 const videos=MOCK_VIDEOS.filter(v=>category==='all'||v.category===category)
 return <>
  <section className="hero"><span className="eyebrow"><Flame size={13}/> The pulse of the internet</span><h1>Discover what&apos;s <span className="gradient-text">going viral.</span></h1><p>Explore videos gaining momentum across the web. Find emerging topics, standout creators and the stories capturing attention.</p>
   <div className="stats-grid"><Stat Icon={Play} value={String(MOCK_VIDEOS.length)} label="Videos tracked"/><Stat Icon={Zap} value={String(MOCK_VIDEOS.filter(v=>(v.viral_score||0)>80).length)} label="High momentum"/><Stat Icon={Activity} value={String(MOCK_INSIGHTS.length)} label="AI insights"/></div>
  </section>
  <div className="section-heading"><div><div className="section-kicker">Explore the feed</div><h2>Top trending videos</h2><p>Hand-picked signals from across the video landscape</p></div></div>
  <CategoryFilter categories={['all',...MOCK_CATEGORIES]} selected={category} onSelect={setCategory}/>
  <VideoGallery videos={videos as any}/>
  <div className="section-heading"><div><div className="section-kicker">What the data says</div><h2>Latest AI insights</h2></div></div>
  <div className="insight-grid">{MOCK_INSIGHTS.map(i=><article className="insight-card" key={i.id}><h3>{i.title}</h3><p>{i.content}</p><div className="confidence">{Math.round(i.confidence*100)}% confidence</div></article>)}</div>
 </>
}
function Stat({Icon,value,label}:{Icon:any;value:string;label:string}){return <div className="stat-card"><div className="stat-icon"><Icon size={18}/></div><div><div className="stat-value">{value}</div><div className="stat-label">{label}</div></div></div>}
