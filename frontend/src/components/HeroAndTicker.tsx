import React from "react";
import {
  ArrowRight,
  CalendarCheck,
  CheckCircle2,
  Clock,
  LayoutDashboard,
  Lock,
  ShieldCheck,
  Star,
} from "lucide-react";
import { TRUST_TICKER_ITEMS } from "../data/caredocData";
import { HealthResponse, MetricsResponse } from "../api";

interface HeroAndTickerProps {
  onOpenModal: (mode: "eligibility" | "consultation" | "careers") => void;
  onOpenWorkspace: () => void;
  health?: HealthResponse;
  metrics?: MetricsResponse;
}

export const HeroAndTicker: React.FC<HeroAndTickerProps> = ({
  onOpenModal,
  onOpenWorkspace,
  health,
  metrics,
}) => {
  const totalDocs = metrics?.documents?.total ?? 1420;
  const completedDocs = metrics?.documents?.by_status?.completed ?? 1417;
  const apiLive = health?.status === "ok";

  return (
    <section id="top" className="relative bg-white overflow-hidden">
      <div
        className="pointer-events-none absolute -top-32 right-0 w-[620px] h-[620px] rounded-full bg-[#00A88F]/6 blur-3xl"
        aria-hidden="true"
      />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-10 items-center">
          {/* Left Column */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-semibold text-[#0F2942]">
              <span className="w-2 h-2 rounded-full bg-[#00A88F]" aria-hidden="true" />
              <span>Trusted by 5,000+ Healthcare Clinics &amp; Care Teams</span>
            </div>

            <h1 className="font-display text-4xl sm:text-5xl lg:text-[54px] font-extrabold text-[#0F2942] leading-[1.08]">
              Clinical Document Intelligence Built for{" "}
              <span className="text-[#00A88F]">Humanized Trust</span>.
            </h1>

            <p className="text-lg text-[#64748B] leading-relaxed max-w-xl">
              CareDoc unites grounded OCR extraction, automated V1–V8 validation,
              semantic search, and HIPAA-certified care specialists—so your teams
              reclaim hours every day with zero audit surprises.
            </p>

            {/* Dual CTAs */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3.5 pt-1">
              <button
                type="button"
                onClick={onOpenWorkspace}
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-[#E05A47] hover:bg-[#C84836] text-white font-semibold text-sm sm:text-base shadow-sm hover:shadow-md transition-all cursor-pointer"
              >
                <LayoutDashboard className="w-4 h-4" aria-hidden="true" />
                <span>Launch Document Workspace</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => onOpenModal("consultation")}
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-white border border-[#CBD5E1] hover:border-[#0F2942] text-[#0F2942] font-semibold text-sm sm:text-base hover:bg-[#F8FAFC] transition-all cursor-pointer"
              >
                <CalendarCheck className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                <span>Book Consultation</span>
              </button>
            </div>

            {/* Mini Rating Badge */}
            <div className="pt-2 flex flex-wrap items-center gap-4">
              <div className="inline-flex items-center gap-2.5 px-3.5 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0]">
                <div className="flex items-center gap-0.5 text-[#F59E0B]" aria-label="4.8 out of 5 stars">
                  {[...Array(5)].map((_, idx) => (
                    <Star key={idx} className="w-4 h-4 fill-current" aria-hidden="true" />
                  ))}
                </div>
                <span className="text-sm font-bold text-[#0F2942]">4.8/5</span>
                <span className="text-xs text-[#64748B]">Verified Rating (500+ Reviews)</span>
              </div>
              <span className="text-xs font-medium text-[#64748B] inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                <span>7-Day Go-Live Guarantee</span>
              </span>
            </div>
          </div>

          {/* Right Column: High-Trust Live Command Desk Visual */}
          <div className="lg:col-span-6 relative">
            <div className="relative rounded-2xl bg-gradient-to-br from-[#0F2942] via-[#133657] to-[#0D4F4F] p-6 sm:p-8 text-white shadow-xl border border-[#E2E8F0]/40">
              <div className="flex items-center justify-between pb-5 border-b border-white/15">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-[#00A88F]/20 border border-[#00A88F]/40 flex items-center justify-center">
                    <ShieldCheck className="w-5 h-5 text-[#00A88F]" aria-hidden="true" />
                  </div>
                  <div>
                    <div className="text-sm font-semibold text-white">
                      CareDoc Live Command Desk
                    </div>
                    <div className="text-xs text-white/70">
                      Grounded OCR, Extraction &amp; Cross-Verification
                    </div>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#00A88F]/20 text-[#5EEAD4] text-xs font-semibold">
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      apiLive ? "bg-[#5EEAD4] animate-pulse" : "bg-[#F59E0B]"
                    }`}
                  />
                  {apiLive ? "Backend Connected" : "Local Mode"}
                </span>
              </div>

              <div className="mt-6 space-y-3.5">
                <div className="rounded-xl bg-white/10 backdrop-blur-xs border border-white/15 p-4 flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-white text-[#0F2942] font-display font-bold text-xs flex items-center justify-center">
                      OCR
                    </div>
                    <div>
                      <div className="text-sm font-semibold text-white">
                        Grounded Multi-Format Ingestion
                      </div>
                      <div className="text-xs text-white/70">
                        PDF, PNG/JPG/TIFF &amp; XLSX/CSV • SHA-256 Deduplicated
                      </div>
                    </div>
                  </div>
                  <span className="px-2.5 py-1 rounded-lg bg-[#00A88F] text-white text-xs font-semibold shrink-0">
                    {apiLive ? `DB ${health?.services.db?.toUpperCase()}` : "Ready"}
                  </span>
                </div>

                <div className="rounded-xl bg-white/10 backdrop-blur-xs border border-white/15 p-4 flex items-center justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-[#E05A47]/20 border border-[#E05A47]/40 text-[#FCA5A5] font-display font-bold text-xs flex items-center justify-center">
                      V8
                    </div>
                    <div>
                      <div className="text-sm font-semibold text-white">
                        Deterministic Validation &amp; Cross-Checks
                      </div>
                      <div className="text-xs text-white/70">
                        Invoice &lt;-&gt; Receipt &amp; Spreadsheet Reconciliation
                      </div>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={onOpenWorkspace}
                    className="px-2.5 py-1 rounded-lg bg-white/15 hover:bg-white/25 text-white text-xs font-semibold shrink-0 transition-colors cursor-pointer"
                  >
                    Open App →
                  </button>
                </div>

                <div className="grid grid-cols-3 gap-3 pt-2">
                  <div className="rounded-xl bg-white/8 border border-white/10 p-3">
                    <div className="text-xs text-white/70">
                      {metrics ? "Indexed Docs" : "Daily Charts"}
                    </div>
                    <div className="text-lg font-display font-bold text-white mt-0.5">
                      {totalDocs.toLocaleString()}
                    </div>
                  </div>
                  <div className="rounded-xl bg-white/8 border border-white/10 p-3">
                    <div className="text-xs text-white/70">
                      {metrics ? "Completed" : "Avg Turnaround"}
                    </div>
                    <div className="text-lg font-display font-bold text-[#5EEAD4] mt-0.5">
                      {metrics ? completedDocs.toLocaleString() : "2.4 hrs"}
                    </div>
                  </div>
                  <div className="rounded-xl bg-white/8 border border-white/10 p-3">
                    <div className="text-xs text-white/70">Audit Pass</div>
                    <div className="text-lg font-display font-bold text-white mt-0.5">
                      99.8%
                    </div>
                  </div>
                </div>
              </div>

              {/* Floating Stat Card 1 */}
              <div className="hidden sm:flex items-center gap-3 bg-white text-[#1E293B] rounded-xl p-3.5 shadow-lg border border-[#E2E8F0] sm:absolute sm:-bottom-6 sm:-left-6">
                <div className="w-10 h-10 rounded-lg bg-[#00A88F]/12 text-[#00A88F] flex items-center justify-center">
                  <Clock className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <div className="text-sm font-display font-bold text-[#0F2942]">
                    14+ Hours Saved
                  </div>
                  <div className="text-xs text-[#64748B]">Per clinician every week</div>
                </div>
              </div>

              {/* Floating Stat Card 2 */}
              <div className="hidden sm:flex items-center gap-2.5 bg-white text-[#1E293B] rounded-xl px-3.5 py-2.5 shadow-lg border border-[#E2E8F0] sm:absolute sm:-top-5 sm:-right-4">
                <Lock className="w-4 h-4 text-[#00A88F]" aria-hidden="true" />
                <span className="text-xs font-bold text-[#0F2942]">
                  HIPAA &amp; SOC 2 Encrypted
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Full-Width Horizontal Trust Ticker */}
      <div className="border-y border-[#E2E8F0] bg-[#F8FAFC] py-4 overflow-hidden">
        <div className="animate-marquee flex items-center gap-10">
          {[...TRUST_TICKER_ITEMS, ...TRUST_TICKER_ITEMS].map((item, index) => (
            <div
              key={`${item}-${index}`}
              className="inline-flex items-center gap-2.5 text-sm font-semibold text-[#0F2942] whitespace-nowrap"
            >
              <CheckCircle2 className="w-4 h-4 text-[#00A88F] shrink-0" aria-hidden="true" />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
