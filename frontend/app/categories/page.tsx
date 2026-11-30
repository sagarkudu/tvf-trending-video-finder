"use client";
import { useState } from "react";
import { MOCK_VIDEOS, MOCK_CATEGORIES } from "@/lib/mock-data";
import { VideoGallery } from "@/components/VideoGallery";
import { CategoryFilter } from "@/components/CategoryFilter";
export default function CategoriesPage() {
  const [selected, setSelected] = useState("all");
  const videos = MOCK_VIDEOS.filter(
    (v) => selected === "all" || v.category === selected,
  );
  return (
    <>
      <div className="section-heading" style={{ marginTop: 0 }}>
        <div>
          <div className="section-kicker">Browse by topic</div>
          <h1 className="page-title">Categories</h1>
          <p className="page-description">
            Explore trending videos by interest and subject.
          </p>
        </div>
      </div>
      <CategoryFilter
        categories={["all", ...MOCK_CATEGORIES]}
        selected={selected}
        onSelect={setSelected}
      />
      <VideoGallery videos={videos as any} />
    </>
  );
}
