"use client"
import { motion } from 'framer-motion'
import { Play, ExternalLink, CheckCircle, Eye, TrendingUp } from 'lucide-react'
interface Video { id:number|null; title:string; description:string|null; original_url:string; thumbnail_url:string|null; creator_name:string|null; source_platform:string|null; category:string|null; verified_view_count:number|null; viral_score:number|null; ranking_position:number|null; verification_confidence:number; trending_rank:number|null }
export function VideoCard({video,index}:{video:Video;index:number;isVisible?:boolean}) {
 const views=(n:number|null)=>!n?'—':n>=1e6?`${(n/1e6).toFixed(1)}M`:n>=1e3?`${(n/1e3).toFixed(1)}K`:String(n)
 return <motion.article className="video-card" initial={{opacity:0,y:14}} animate={{opacity:1,y:0}} transition={{duration:.25,delay:Math.min(index*.035,.25)}}>
  <div className="video-thumb">{video.thumbnail_url?<img src={video.thumbnail_url} alt={video.title} loading="lazy" onError={e=>{e.currentTarget.style.display='none'}}/>:<div className="thumb-placeholder"><Play size={38}/></div>}
   {(video.trending_rank||video.ranking_position)&&<span className="rank-badge">#{video.trending_rank||video.ranking_position}</span>}
   {video.verification_confidence>.8&&<span className="verified-badge"><CheckCircle size={11} style={{display:'inline',marginRight:4}}/>Verified</span>}
  </div><div className="video-body"><h3 className="video-title">{video.title}</h3><div className="video-meta">{video.creator_name&&<span>{video.creator_name}</span>}{video.source_platform&&<span className="meta-pill">{video.source_platform}</span>}{video.category&&<span className="meta-pill">{video.category.replace(/_/g,' ')}</span>}</div>
  <div className="video-bottom"><div className="video-metric">{video.viral_score!==null&&video.viral_score!==undefined&&<span className="score"><TrendingUp size={12} style={{display:'inline',marginRight:4}}/>{Math.round(video.viral_score)}</span>}{video.verified_view_count!==null&&<span><Eye size={12} style={{display:'inline',marginRight:4}}/>{views(video.verified_view_count)} views</span>}</div><a className="external-link" href={video.original_url} target="_blank" rel="noopener noreferrer" aria-label="Open original video"><ExternalLink size={16}/></a></div></div>
 </motion.article>
}
