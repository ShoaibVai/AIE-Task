import React from "react";
import { ArrowRight, BookOpen, CheckCircle2, Users } from "lucide-react";
import { CAREERS_REQUIREMENTS, INSIGHTS } from "../data/caredocsData";

interface InsightsAndCareersProps {
  onOpenModal: (mode: "eligibility" | "consultation" | "careers") => void;
}

export const InsightsAndCareers: React.FC<InsightsAndCareersProps> = ({
  onOpenModal,
}) => {
  return (
    <section id="insights" className="bg-white py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Insights / Blog Header */}
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
          <div>
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
              <BookOpen className="w-4 h-4" aria-hidden="true" />
              <span>CareDocs Insights &amp; Research</span>
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-[#0F2942] mt-2">
              Latest Perspectives on Clinical Operations
            </h2>
          </div>
          <a
            href="#insights"
            className="inline-flex items-center gap-1.5 text-sm font-bold text-[#0F2942] hover:text-[#00A88F] transition-colors"
          >
            <span>Explore All Articles</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </a>
        </div>

        {/* 3-Card Articles Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {INSIGHTS.map((article) => (
            <article
              key={article.title}
              className="group rounded-2xl bg-[#F8FAFC] border border-[#E2E8F0] p-6 flex flex-col justify-between hover:bg-white hover:shadow-lg hover:border-[#00A88F]/40 transition-all"
            >
              <div>
                <div className="flex items-center justify-between text-xs text-[#64748B] mb-4">
                  <span className="px-2.5 py-1 rounded-full bg-white border border-[#E2E8F0] font-bold text-[#0F2942]">
                    {article.category}
                  </span>
                  <span>{article.readTime}</span>
                </div>
                <h3 className="font-display text-lg font-bold text-[#0F2942] group-hover:text-[#00A88F] transition-colors leading-snug">
                  {article.title}
                </h3>
                <p className="text-sm text-[#64748B] mt-2.5 leading-relaxed">
                  {article.excerpt}
                </p>
              </div>

              <div className="mt-6 pt-4 border-t border-[#E2E8F0] flex items-center justify-between text-xs">
                <div>
                  <div className="font-bold text-[#1E293B]">{article.author}</div>
                  <div className="text-[#64748B]">{article.date}</div>
                </div>
                <span className="inline-flex items-center gap-1 font-bold text-[#0F2942] group-hover:text-[#00A88F]">
                  Read
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </div>
            </article>
          ))}
        </div>

        {/* Compact, High-Trust Join Our Team Recruitment Banner */}
        <div
          id="careers"
          className="mt-16 rounded-3xl bg-gradient-to-r from-[#0F2942] to-[#0D4F4F] p-8 sm:p-10 text-white shadow-xl flex flex-col lg:flex-row items-start lg:items-center justify-between gap-8"
        >
          <div className="space-y-4 max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/15 text-[#5EEAD4] text-xs font-bold">
              <Users className="w-4 h-4" aria-hidden="true" />
              <span>Join Our Clinical Operations Team</span>
            </div>
            <h3 className="font-display text-2xl sm:text-3xl font-extrabold text-white">
              Bring Your Clinical Expertise to a Supportive, Remote-First Team
            </h3>
            <div className="flex flex-wrap gap-x-6 gap-y-2 pt-1">
              {CAREERS_REQUIREMENTS.map((req) => (
                <div
                  key={req}
                  className="inline-flex items-center gap-2 text-xs sm:text-sm text-white/90"
                >
                  <CheckCircle2
                    className="w-4 h-4 text-[#5EEAD4] shrink-0"
                    aria-hidden="true"
                  />
                  <span>{req}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="shrink-0 w-full lg:w-auto">
            <button
              type="button"
              onClick={() => onOpenModal("careers")}
              className="w-full lg:w-auto px-7 py-4 rounded-xl bg-[#E05A47] hover:bg-[#C84836] text-white font-bold text-sm sm:text-base shadow-md inline-flex items-center justify-center gap-2 transition-colors cursor-pointer"
            >
              <span>Apply Now</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
};
