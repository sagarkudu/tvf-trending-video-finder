import './globals.css'
import type { Metadata } from 'next'
import Link from 'next/link'
import { TrendingUp, Search, Home, Flame, Tags, Activity, Cable } from 'lucide-react'

export const metadata: Metadata = { title: 'Viral Video Discovery', description: 'AI-powered discovery of trending videos from across the internet.' }
const nav = [
  { href: '/', label: 'Home', Icon: Home },
  { href: '/trending', label: 'Trending', Icon: Flame },
  { href: '/categories', label: 'Categories', Icon: Tags },
  { href: '/insights', label: 'Insights', Icon: Activity },
  { href: '/sources', label: 'Sources', Icon: Cable },
]
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body><div className="site-shell">
    <header className="site-header"><div className="header-inner">
      <Link href="/" className="brand"><span className="brand-mark"><TrendingUp size={21}/></span><span>Viral<span className="brand-light">Scope</span></span></Link>
      <nav className="main-nav">{nav.map(({href,label,Icon}) => <Link href={href} key={href}><Icon size={16}/>{label}</Link>)}</nav>
      <Link href="/search" className="search-link"><Search size={17}/><span>Search videos</span></Link>
    </div></header>
    <main className="main-content">{children}</main>
    <footer className="site-footer">ViralScope <span>Discover the momentum behind what matters.</span></footer>
  </div></body></html>
}
