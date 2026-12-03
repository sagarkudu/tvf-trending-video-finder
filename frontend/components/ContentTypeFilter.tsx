"use client"

interface Props {
  selected: "all" | "reels" | "videos"
  onSelect: (type: "all" | "reels" | "videos") => void
}

export function ContentTypeFilter({ selected, onSelect }: Props) {
  const options = [
    { value: "all", label: "All" },
    { value: "reels", label: "Reels" },
    { value: "videos", label: "Videos" },
  ] as const

  return (
    <div className="filter-row" role="group" aria-label="Content type filter">
      {options.map((opt) => (
        <button
          type="button"
          key={opt.value}
          onClick={() => onSelect(opt.value)}
          className={`filter-chip ${selected === opt.value ? "active" : ""}`}
          aria-pressed={selected === opt.value}
        >
          {opt.label}
        </button>
      ))}
    </div>
  )
}