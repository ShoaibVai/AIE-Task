import React from "react";
import { Award, ShieldCheck } from "lucide-react";
import { ACCREDITATIONS, IMPACT_STATS } from "../data/caredocsData";

export const ImpactBar: React.FC = () => {
  return (
    <section className="bg-white py-16 lg:py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* 4-Column Stat Grid */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-6 lg:gap-8">
          {IMPACT_STATS.map((stat) => (
            <div
              key={stat.label}
              className="rounded-2xl bg-[#F8FAFC] border border-[#E2E8F0] p-6 hover:shadow-md hover:border-[#00A88F]/40 transition-all"
            >
              <div className="font-display text-3xl sm:text-4xl font-extrabold text-[#0F2942]">
                {stat.value}
              </div>
              <div className="text-sm font-bold text-[#1E293B] mt-1.5">
                {stat.label}
              </div>
              <div className="text-xs text-[#64748B] mt-1">{stat.detail}</div>
            </div>
          ))}
        </div>

        {/* Monochrome-to-Color Trust & Certification Strip */}
        <div className="mt-12 pt-10 border-t border-[#E2E8F0] flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#64748B]">
            <ShieldCheck className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
            <span>Independently Audited &amp; Healthcare Accredited</span>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-4 sm:gap-6">
            {ACCREDITATIONS.map((badge) => (
              <div
                key={badge.name}
                className="group flex items-center gap-2.5 px-4 py-2.5 rounded-xl border border-[#E2E8F0] bg-white grayscale hover:grayscale-0 hover:border-[#00A88F] hover:shadow-sm transition-all"
              >
                <Award
                  className="w-5 h-5 text-[#64748B] group-hover:text-[#00A88F] transition-colors"
                  aria-hidden="true"
                />
                <div className="text-left">
                  <div className="text-xs font-extrabold text-[#1E293B] group-hover:text-[#0F2942]">
                    {badge.name}
                  </div>
                  <div className="text-[11px] text-[#64748B]">{badge.subtitle}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};
