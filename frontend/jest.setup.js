import '@testing-library/jest-dom'

// Mock framer-motion
jest.mock('framer-motion', () => ({
  motion: {
    div: ({ children, ...props }) => <div {...props}>{children}</div>,
    article: ({ children, ...props }) => <article {...props}>{children}</article>,
    button: ({ children, ...props }) => <button {...props}>{children}</button>,
  },
  AnimatePresence: ({ children }) => children,
}))

// Mock lucide-react
jest.mock('lucide-react', () => ({
  Play: () => <svg data-testid="play-icon" />,
  ExternalLink: () => <svg data-testid="external-link-icon" />,
  CheckCircle: () => <svg data-testid="check-circle-icon" />,
  Eye: () => <svg data-testid="eye-icon" />,
  TrendingUp: () => <svg data-testid="trending-up-icon" />,
  Flame: () => <svg data-testid="flame-icon" />,
  Zap: () => <svg data-testid="zap-icon" />,
  Activity: () => <svg data-testid="activity-icon" />,
  Search: () => <svg data-testid="search-icon" />,
  Home: () => <svg data-testid="home-icon" />,
  Tags: () => <svg data-testid="tags-icon" />,
  ChevronLeft: () => <svg data-testid="chevron-left-icon" />,
  ChevronRight: () => <svg data-testid="chevron-right-icon" />,
  Pause: () => <svg data-testid="pause-icon" />,
  X: () => <svg data-testid="x-icon" />,
  Filter: () => <svg data-testid="filter-icon" />,
  BarChart3: () => <svg data-testid="bar-chart-icon" />,
  Clock: () => <svg data-testid="clock-icon" />,
  Brain: () => <svg data-testid="brain-icon" />,
  Grid: () => <svg data-testid="grid-icon" />,
  Tag: () => <svg data-testid="tag-icon" />,
  ArrowRight: () => <svg data-testid="arrow-right-icon" />,
}))
