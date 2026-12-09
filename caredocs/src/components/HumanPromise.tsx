import React, { useState } from "react";
import { ArrowRight, Quote, ShieldCheck, X } from "lucide-react";

const LEADERSHIP_TEAM = [
  {
    name: "Dr. Elena Vance, MD, MPH",
    title: "Chief Medical Officer",
    bio: "18 years leading outpatient clinical quality and documentation modernization across academic health systems.",
  },
  {
    name: "Marcus Holloway, RN, MSN",
    title: "VP of Care Coordination",
    bio: "Oversees CareDocs' 24/7 bilingual RN desk and 30-day post-discharge follow-up protocols.",
  },
  {
    name: "Priya Nair, RHIA, CPHQ",
    title: "Head of Compliance & Audit",
    bio: "Leads HIPAA, SOC 2 Type II, and payer documentation integrity across 15,000+ specialists.",
  },
];

export const HumanPromise: React.FC = () => {
  const [teamOpen, setTeamOpen] = useState(false);

  return (
    <section id="human-promise" className="bg-[#F8FAFC] py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-14 items-center">
          {/* Left: Warm Human Photography */}
          <div className="lg:col-span-5 relative">
            <div className="relative rounded-2xl overflow-hidden border border-[#E2E8F0] shadow-lg bg-white">
              <img
                src="/images/leadership-promise.jpg"
                alt="Dr. Elena Vance, Chief Medical Officer at CareDocs, smiling warmly in a sunlit clinic"
                className="w-full h-[400px] sm:h-[440px] object-cover object-top"
              />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-[#0F2942]/90 via-[#0F2942]/45 to-transparent p-6 text-white">
                <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#5EEAD4]">
                  <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                  <span>Clinician-Led Governance</span>
                </div>
                <div className="font-display font-bold text-lg mt-1">
                  Dr. Elena Vance, MD, MPH
                </div>
                <div className="text-xs text-white/80">
                  Chief Medical Officer, CareDocs
                </div>
              </div>
            </div>
          </div>

          {/* Right: Featured Blockquote & Values */}
          <div className="lg:col-span-7 space-y-6">
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
              <span className="w-6 h-0.5 bg-[#00A88F]" aria-hidden="true" />
              The Human Promise
            </span>

            <Quote className="w-10 h-10 text-[#00A88F]/40" aria-hidden="true" />

            <blockquote className="font-display text-2xl sm:text-3xl font-bold text-[#0F2942] leading-snug">
              “Behind every clinical chart is a clinician who deserves to go home
              on time—and a patient waiting for timely care. Our promise is to
              protect both with unwavering precision and genuine human warmth.”
            </blockquote>

            <div className="pt-2">
              <div className="font-display font-bold text-base text-[#1E293B]">
                Dr. Elena Vance, MD, MPH
              </div>
              <div className="text-sm text-[#64748B]">
                Chief Medical Officer • Former Outpatient Medical Director
              </div>
            </div>

            <div className="pt-2 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={() => setTeamOpen(true)}
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-sm font-semibold transition-colors cursor-pointer"
              >
                <span>Meet Our Team</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </button>
              <span className="text-xs text-[#64748B]">
                100% US-credentialed clinical leadership oversight
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Team Modal */}
      {teamOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0F2942]/50 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="team-modal-title"
        >
          <div className="bg-white rounded-2xl max-w-2xl w-full p-6 sm:p-8 shadow-2xl border border-[#E2E8F0]">
            <div className="flex items-center justify-between pb-4 border-b border-[#E2E8F0]">
              <div>
                <h3
                  id="team-modal-title"
                  className="font-display text-2xl font-bold text-[#0F2942]"
                >
                  CareDocs Clinical Leadership
                </h3>
                <p className="text-xs text-[#64748B] mt-0.5">
                  Physicians, nurses, and health information leaders guiding every pod.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setTeamOpen(false)}
                aria-label="Close leadership modal"
                className="p-2 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
              >
                <X className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>

            <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-4">
              {LEADERSHIP_TEAM.map((leader) => (
                <div
                  key={leader.name}
                  className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 space-y-2"
                >
                  <div className="w-10 h-10 rounded-full bg-[#0F2942] text-white font-display font-bold text-xs flex items-center justify-center">
                    {leader.name
                      .split(" ")
                      .slice(0, 2)
                      .map((n) => n[0])
                      .join("")}
                  </div>
                  <div className="font-display font-bold text-sm text-[#0F2942]">
                    {leader.name}
                  </div>
                  <div className="text-xs font-semibold text-[#00A88F]">
                    {leader.title}
                  </div>
                  <p className="text-xs text-[#64748B] leading-relaxed">
                    {leader.bio}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
