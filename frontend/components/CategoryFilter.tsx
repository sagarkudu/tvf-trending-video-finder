"use client"
interface Props{categories:string[];selected:string;onSelect:(category:string)=>void}
export function CategoryFilter({categories,selected,onSelect}:Props){return <div className="filter-row">{categories.map(category=><button type="button" key={category} onClick={()=>onSelect(category)} className={`filter-chip ${selected===category?'active':''}`}>{category==='all'?'All topics':category.replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase())}</button>)}</div>}
