import './globals.css'
import type { Metadata } from 'next'
import Link from 'next/link'
import { Menu, Home, TrendingUp, BarChart3, Search } from 'lucide-react'

export const metadata: Metadata = {
  title: 'Viral Video Discovery',
  description: 'AI-powered multi-source viral video platform',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-background text-foreground">
        <div className="flex flex-col min-h-[100vh]">
          <header className="border-b bg-card/50 backdrop-blur supports-[backdrop-filter]:bg-card/50">
            <div className="container flex h-14 items-center justify-between">
              <Link href="/" className="flex items-center space-x-2">
                <div className="rounded-xl bg-primary p-2">
                  <TrendingUp className="h-6 w-6 text-primary-foreground" />
                </div>
                <span className="font-bold">Viral Video Discovery</span>
              </Link>
              <nav className="hidden md:flex items-center space-x-6">
                <Link href="/" className="text-sm font-medium hover:text-primary transition-colors">
                  Home
                </Link>
                <Link href="/trending" className="text-sm font-medium hover:text-primary transition-colors">
                  Trending
                </Link>
                <Link href="/categories" className="text-sm font-medium hover:text-primary transition-colors">
                  Categories
                </Link>
                <Link href="/insights" className="text-sm font-medium hover:text-primary transition-colors">
                  Insights
                </Link>
              </nav>
              <div className="flex items-center space-x-2">
                <Link href="/search">
                  <button className="inline-flex items-center justify-center rounded-md text-sm font-medium transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 bg-secondary text-secondary-foreground shadow-sm px-3 py-2">
                    <Search className="h-4 w-4 mr-2" />
                    Search
                  </button>
                </Link>
              </div>
            </div>
          </header>
          <main className="flex-1">
            {children}
          </main>
        </div>
      </body>
    </html>
  )
}