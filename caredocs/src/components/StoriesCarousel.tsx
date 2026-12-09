import React, { useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Play,
  Sparkles,
  X,
} from "lucide-react";
import { STORIES, StoryItem } from "../data/caredocsData";

type FilterCategory = "All" | "Client Outcomes" | "Culture & Awards";

export const StoriesCarousel: React.FC = () => {
  const [filter, setFilter] = useState<FilterCategory>("All");
  const [activeStory, setActiveStory] = useState<StoryItem | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const filteredStories =
    filter === "All"
      ? STORIES
      : STORIES.filter((s) => s.category === filter);

  const scrollByAmount = (dir: "left" | "right") => {
    if (!scrollRef.current) return;
    const offset = dir === "left" ? -380 : 380;
    scrollRef.current.scrollBy({ left: offset, behavior: "smooth" });
  };

  return (
    <section id="stories" className="bg-[#F8FAFC] py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Header & Filter Controls */}
        <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6 mb-10">
          <div>
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
              <Sparkles className="w-4 h-4" aria-hidden="true" />
              <span>Social Proof, Culture &amp; Stories</span>
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-[#0F2942] mt-2">
              Real Clinics. Real Hours Reclaimed.
            </h2>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4">
            {/* Category Filter Pills */}
            <div className="inline-flex p-1 rounded-xl bg-white border border-[#E2E8F0]">
              {(["All", "Client Outcomes", "Culture & Awards"] as const).map(
                (tab) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setFilter(tab)}
                    className={`px-3.5 py-2 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                      filter === tab
                        ? "bg-[#0F2942] text-white"
                        : "text-[#64748B] hover:text-[#0F2942]"
                    }`}
                  >
                    {tab}
                  </button>
                )
              )}
            </div>

            {/* Carousel Arrows */}
            <div className="hidden sm:flex items-center gap-2">
              <button
                type="button"
                onClick={() => scrollByAmount("left")}
                aria-label="Scroll stories left"
                className="p-2.5 rounded-xl bg-white border border-[#E2E8F0] text-[#0F2942] hover:border-[#00A88F] hover:text-[#00A88F] transition-colors cursor-pointer"
              >
                <ChevronLeft className="w-4 h-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => scrollByAmount("right")}
                aria-label="Scroll stories right"
                className="p-2.5 rounded-xl bg-white border border-[#E2E8F0] text-[#0F2942] hover:border-[#00A88F] hover:text-[#00A88F] transition-colors cursor-pointer"
              >
                <ChevronRight className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>

        {/* Horizontal Scrollable Gallery */}
        <div
          ref={scrollRef}
          className="flex gap-6 overflow-x-auto no-scrollbar pb-2 snap-x snap-mandatory"
        >
          {filteredStories.map((story, idx) => {
            const usePhoto = story.id === "best-places-2026";
            const bgGradient =
              idx % 2 === 0
                ? "from-[#0F2942] to-[#0D4F4F]"
                : "from-[#133657] to-[#008A75]";

            return (
              <article
                key={story.id}
                className="snap-start shrink-0 w-[310px] sm:w-[360px] bg-white rounded-2xl border border-[#E2E8F0] overflow-hidden hover:shadow-lg transition-all flex flex-col justify-between"
              >
                <div>
                  {/* Thumbnail with Play Overlay */}
                  <button
                    type="button"
                    onClick={() => setActiveStory(story)}
                    aria-label={`Play story: ${story.title}`}
                    className="relative w-full h-48 block overflow-hidden group text-left cursor-pointer"
                  >
                    {usePhoto ? (
                      <img
                        src="/images/leadership-promise.jpg"
                        alt={story.title}
                        className="w-full h-full object-cover object-top group-hover:scale-105 transition-transform duration-300"
                      />
                    ) : (
                      <div
                        className={`w-full h-full bg-gradient-to-br ${bgGradient} p-5 flex flex-col justify-between`}
                      >
                        <div className="flex justify-between items-start">
                          <span className="px-2.5 py-1 rounded-full bg-white/15 text-white text-[11px] font-bold">
                            {story.tag}
                          </span>
                          <span className="px-2.5 py-1 rounded-full bg-[#00A88F] text-white text-[11px] font-bold">
                            {story.metric}
                          </span>
                        </div>
                        <div className="text-white/85 text-xs font-medium">
                          CareDocs Featured Case Study
                        </div>
                      </div>
                    )}

                    {/* Dark overlay & Play Button */}
                    <div className="absolute inset-0 bg-[#0F2942]/25 group-hover:bg-[#0F2942]/40 transition-colors flex items-center justify-center">
                      <span className="w-12 h-12 rounded-full bg-white text-[#0F2942] shadow-lg flex items-center justify-center group-hover:scale-110 transition-transform">
                        <Play className="w-5 h-5 fill-current ml-0.5" aria-hidden="true" />
                      </span>
                    </div>

                    <span className="absolute bottom-3 left-3 px-2.5 py-1 rounded-lg bg-[#0F2942]/80 backdrop-blur-xs text-white text-[11px] font-semibold">
                      {story.duration}
                    </span>
                  </button>

                  <div className="p-6">
                    <div className="flex items-center justify-between gap-2 mb-2">
                      <span className="text-xs font-bold text-[#00A88F]">
                        {story.category}
                      </span>
                      <span className="text-xs font-semibold text-[#0F2942] bg-[#F8FAFC] px-2 py-0.5 rounded-md border border-[#E2E8F0]">
                        {story.metric}
                      </span>
                    </div>
                    <h3 className="font-display text-lg font-bold text-[#0F2942] leading-snug">
                      {story.title}
                    </h3>
                    <p className="text-sm text-[#64748B] mt-2.5 italic leading-relaxed">
                      “{story.quote}”
                    </p>
                  </div>
                </div>

                <div className="px-6 pb-5 pt-3 border-t border-[#F1F5F9]">
                  <div className="text-sm font-bold text-[#1E293B]">
                    {story.person}
                  </div>
                  <div className="text-xs text-[#64748B]">{story.role}</div>
                </div>
              </article>
            );
          })}
        </div>
      </div>

      {/* Story Video/Transcript Preview Modal */}
      {activeStory && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0F2942]/60 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="story-modal-title"
        >
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 sm:p-8 shadow-2xl border border-[#E2E8F0]">
            <div className="flex items-start justify-between gap-4">
              <span className="px-3 py-1 rounded-full bg-[#00A88F]/12 text-[#00A88F] text-xs font-bold">
                {activeStory.tag} • {activeStory.metric}
              </span>
              <button
                type="button"
                onClick={() => setActiveStory(null)}
                aria-label="Close story modal"
                className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
              >
                <X className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>
            <h3
              id="story-modal-title"
              className="font-display text-xl font-bold text-[#0F2942] mt-4"
            >
              {activeStory.title}
            </h3>
            <p className="mt-3 text-sm text-[#1E293B] leading-relaxed bg-[#F8FAFC] p-4 rounded-xl border border-[#E2E8F0] italic">
              “{activeStory.quote}”
            </p>
            <div className="mt-4 text-xs text-[#64748B]">
              Featured Speaker:{" "}
              <span className="font-bold text-[#0F2942]">
                {activeStory.person}
              </span>{" "}
              ({activeStory.role})
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
