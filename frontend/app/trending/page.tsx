import { VideoGallery } from '@/components/VideoGallery'
import { MOCK_VIDEOS } from '@/lib/mock-data'
export default function TrendingPage(){return <><div className="section-heading" style={{marginTop:0}}><div><div className="section-kicker">Live discovery</div><h1 className="page-title">Trending now</h1><p className="page-description">Videos ranked by viral momentum and verified engagement.</p></div></div><VideoGallery videos={MOCK_VIDEOS as any}/></>}
