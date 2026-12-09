import React from "react";
import { ArrowRight } from "lucide-react";
import { ONBOARDING_STEPS } from "../data/caredocsData";

export const OnboardingSteps: React.FC = () => {
  return (
    <section id="onboarding" className="bg-white py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto mb-14">
          <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
            <span>4-Step Onboarding Process</span>
          </span>
          <h2 className="font-display text-3xl sm:text-4xl font-extrabold text-[#0F2942] mt-2">
            From First Assessment to Full Launch in 7 Days
          </h2>
          <p className="text-[#64748B] mt-3 text-base sm:text-lg">
            Zero IT headaches. We configure directly around your existing EHR,
            templates, and clinical preferences.
          </p>
        </div>

        {/* 4-Step Connected Horizontal Flow */}
        <div className="relative grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {/* Desktop Connector Line */}
          <div
            className="hidden lg:block absolute top-11 left-[12%] right-[12%] h-0.5 bg-[#E2E8F0] z-0"
            aria-hidden="true"
          />

          {ONBOARDING_STEPS.map((item, idx) => (
            <div
              key={item.step}
              className="relative z-10 bg-[#F8FAFC] rounded-2xl border border-[#E2E8F0] p-6 hover:bg-white hover:shadow-lg hover:border-[#00A88F]/50 transition-all"
            >
              <div className="flex items-center justify-between mb-5">
                <span className="w-11 h-11 rounded-xl bg-[#0F2942] text-white font-display font-extrabold text-sm flex items-center justify-center shadow-sm">
                  {item.step}
                </span>
                <span className="px-2.5 py-1 rounded-full bg-[#00A88F]/10 text-[#00A88F] text-xs font-bold">
                  {item.duration}
                </span>
              </div>

              <h3 className="font-display text-lg font-bold text-[#0F2942]">
                {item.title}
              </h3>
              <p className="text-sm text-[#64748B] leading-relaxed mt-2">
                {item.description}
              </p>

              {idx < ONBOARDING_STEPS.length - 1 && (
                <div className="hidden lg:flex items-center justify-end mt-4 text-[#00A88F]">
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
};
