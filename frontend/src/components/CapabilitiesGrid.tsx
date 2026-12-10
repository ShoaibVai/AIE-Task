import React, { useState } from "react";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  FileCheck2,
  HeartHandshake,
  ShieldCheck,
  X,
} from "lucide-react";
import { CAPABILITIES, CapabilityItem } from "../data/caredocData";

const ICON_MAP = {
  FileCheck2,
  ShieldCheck,
  HeartHandshake,
  ClipboardCheck,
  Activity,
};

interface CapabilitiesGridProps {
  onOpenModal: (mode: "eligibility" | "consultation" | "careers") => void;
  onOpenWorkspaceTab: (tab: "documents" | "search" | "crosschecks") => void;
}

export const CapabilitiesGrid: React.FC<CapabilitiesGridProps> = ({
  onOpenModal,
  onOpenWorkspaceTab,
}) => {
  const [selectedService, setSelectedService] = useState<CapabilityItem | null>(
    null
  );

  return (
    <section id="capabilities" className="bg-[#F8FAFC] py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-12">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
              <span className="w-6 h-0.5 bg-[#00A88F]" aria-hidden="true" />
              Core Operational Capabilities
            </span>
            <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-[#0F2942] mt-2">
              Structured Clinical &amp; Document Intelligence Across Every Touchpoint
            </h2>
            <p className="text-[#64748B] mt-3 text-base sm:text-lg">
              Modular, HIPAA-certified pipelines and specialist teams that integrate
              into your existing workflows within days—never weeks.
            </p>
          </div>
          <button
            type="button"
            onClick={() => onOpenWorkspaceTab("documents")}
            className="inline-flex items-center gap-1.5 text-sm font-bold text-[#0F2942] hover:text-[#00A88F] transition-colors shrink-0 cursor-pointer"
          >
            <span>Open Live Workspace</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {CAPABILITIES.map((cap) => {
            const Icon = ICON_MAP[cap.iconName];
            return (
              <article
                key={cap.index}
                className="group bg-white rounded-2xl border border-[#E2E8F0] p-7 flex flex-col justify-between hover:shadow-lg hover:border-[#00A88F]/50 transition-all duration-200"
              >
                <div>
                  <div className="flex items-center justify-between mb-6">
                    <span className="inline-flex items-center justify-center px-3 py-1 rounded-lg bg-[#00A88F]/10 text-[#00A88F] font-display font-extrabold text-sm">
                      {cap.index}
                    </span>
                    <div className="w-11 h-11 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] group-hover:bg-[#0F2942] group-hover:border-[#0F2942] text-[#0F2942] group-hover:text-white flex items-center justify-center transition-colors">
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                  </div>

                  <h3 className="font-display text-xl font-bold text-[#0F2942] group-hover:text-[#00A88F] transition-colors">
                    {cap.title}
                  </h3>
                  <p className="text-sm text-[#64748B] leading-relaxed mt-2.5 line-clamp-2">
                    {cap.description}
                  </p>
                </div>

                <div className="mt-6 pt-5 border-t border-[#F1F5F9] flex items-center justify-between">
                  <span className="text-xs font-semibold text-[#64748B]">
                    {cap.sla}
                  </span>
                  <button
                    type="button"
                    onClick={() => setSelectedService(cap)}
                    className="inline-flex items-center gap-1.5 text-sm font-bold text-[#0F2942] group-hover:text-[#00A88F] transition-colors cursor-pointer"
                  >
                    <span>Learn More</span>
                    <ArrowRight
                      className="w-4 h-4 group-hover:translate-x-1 transition-transform"
                      aria-hidden="true"
                    />
                  </button>
                </div>
              </article>
            );
          })}

          <article className="rounded-2xl bg-[#0F2942] text-white p-7 flex flex-col justify-between shadow-md">
            <div>
              <span className="inline-flex items-center px-3 py-1 rounded-lg bg-white/15 text-[#5EEAD4] font-display font-bold text-xs uppercase tracking-wider">
                Custom Architecture
              </span>
              <h3 className="font-display text-xl font-bold text-white mt-5">
                Need a Tailored Multi-Site Rollout?
              </h3>
              <p className="text-sm text-white/80 leading-relaxed mt-2.5">
                Combine dedicated RNs, OCR ingestion pipelines, and cross-check
                auditors under one custom SLA for health systems and MSOs.
              </p>
            </div>
            <div className="mt-6 pt-5 border-t border-white/15">
              <button
                type="button"
                onClick={() => onOpenModal("consultation")}
                className="w-full py-3 px-4 rounded-xl bg-[#00A88F] hover:bg-[#008A75] text-white text-sm font-bold inline-flex items-center justify-center gap-2 transition-colors cursor-pointer"
              >
                <span>Design Your Care Pod</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </article>
        </div>
      </div>

      {selectedService && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0F2942]/50 backdrop-blur-xs"
          role="dialog"
          aria-modal="true"
          aria-labelledby="capability-modal-title"
        >
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 sm:p-8 shadow-2xl border border-[#E2E8F0]">
            <div className="flex items-start justify-between gap-4">
              <div className="flex items-center gap-3">
                <span className="px-3 py-1 rounded-lg bg-[#00A88F]/12 text-[#00A88F] font-display font-extrabold text-sm">
                  {selectedService.index}
                </span>
                <span className="text-xs font-semibold text-[#64748B]">
                  {selectedService.sla}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedService(null)}
                aria-label="Close service details"
                className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
              >
                <X className="w-5 h-5" aria-hidden="true" />
              </button>
            </div>

            <h3
              id="capability-modal-title"
              className="font-display text-2xl font-bold text-[#0F2942] mt-4"
            >
              {selectedService.title}
            </h3>
            <p className="text-sm text-[#64748B] mt-2 leading-relaxed">
              {selectedService.description}
            </p>

            <div className="mt-6 space-y-3 bg-[#F8FAFC] rounded-xl p-4 border border-[#E2E8F0]">
              <div className="text-xs font-bold uppercase tracking-wider text-[#0F2942]">
                Included Deliverables
              </div>
              {selectedService.deliverables.map((item) => (
                <div key={item} className="flex items-start gap-2.5 text-sm text-[#1E293B]">
                  <CheckCircle2
                    className="w-4 h-4 text-[#00A88F] shrink-0 mt-0.5"
                    aria-hidden="true"
                  />
                  <span>{item}</span>
                </div>
              ))}
            </div>

            <div className="mt-6 flex items-center justify-end gap-3">
              {selectedService.workspaceTab && (
                <button
                  type="button"
                  onClick={() => {
                    const target = selectedService.workspaceTab!;
                    setSelectedService(null);
                    onOpenWorkspaceTab(target);
                  }}
                  className="px-4 py-2.5 rounded-xl border border-[#CBD5E1] text-sm font-semibold text-[#0F2942] hover:bg-[#F8FAFC] cursor-pointer"
                >
                  Open in Workspace
                </button>
              )}
              <button
                type="button"
                onClick={() => {
                  setSelectedService(null);
                  onOpenModal("eligibility");
                }}
                className="px-5 py-2.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white text-sm font-semibold inline-flex items-center gap-1.5 transition-colors cursor-pointer"
              >
                <span>Check Eligibility</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
};
