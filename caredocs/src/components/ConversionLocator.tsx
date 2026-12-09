import React, { useMemo, useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  MapPin,
  Search,
  Sparkles,
} from "lucide-react";
import { REGION_COVERAGES, RegionCoverage } from "../data/caredocsData";

export const ConversionLocator: React.FC = () => {
  // Left Form State
  const [fullName, setFullName] = useState("");
  const [contact, setContact] = useState("");
  const [careType, setCareType] = useState("Multi-Specialty Outpatient Clinic");
  const [timeline, setTimeline] = useState<"immediate" | "30days" | "exploring">("immediate");
  const [submitted, setSubmitted] = useState(false);

  // Right Locator State
  const [query, setQuery] = useState("");
  const [selectedRegion, setSelectedRegion] = useState<RegionCoverage>(
    REGION_COVERAGES[0]
  );

  const matchedRegion = useMemo(() => {
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return selectedRegion;
    const found = REGION_COVERAGES.find(
      (r) =>
        r.label.toLowerCase().includes(trimmed) ||
        r.states.toLowerCase().includes(trimmed)
    );
    return found ?? {
      id: "custom-zip",
      label: `Coverage for "${query.trim()}"`,
      states: "Verified US Service Area + Remote Pod",
      specialists: "420+ credentialed specialists nearby",
      launchTime: "5–7 business days",
      ehrSupport: "Epic, Athenahealth, eClinicalWorks & FHIR",
    };
  }, [query, selectedRegion]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim() || !contact.trim()) return;
    setSubmitted(true);
  };

  return (
    <section id="conversion-locator" className="bg-white py-20 border-b border-[#E2E8F0]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="rounded-3xl bg-[#0F2942] p-6 sm:p-10 lg:p-12 shadow-xl border border-[#0F2942]">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-stretch">
            {/* Left Side: Quick Assessment / Eligibility Form */}
            <div className="lg:col-span-7 bg-white rounded-2xl p-6 sm:p-8 shadow-sm">
              <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#00A88F]">
                <Sparkles className="w-4 h-4" aria-hidden="true" />
                <span>2-Minute Practice Eligibility</span>
              </div>
              <h2 className="font-display text-2xl sm:text-3xl font-extrabold text-[#0F2942] mt-2">
                Get Your Custom CareDocs Readiness Plan
              </h2>
              <p className="text-sm text-[#64748B] mt-1.5">
                Receive a tailored specialist staffing &amp; ROI estimate within 24 hours.
              </p>

              {submitted ? (
                <div className="mt-8 rounded-2xl bg-[#F8FAFC] border border-[#00A88F]/40 p-6 text-center space-y-3">
                  <div className="w-12 h-12 rounded-full bg-[#00A88F]/15 text-[#00A88F] flex items-center justify-center mx-auto">
                    <CheckCircle2 className="w-6 h-6" aria-hidden="true" />
                  </div>
                  <h3 className="font-display text-xl font-bold text-[#0F2942]">
                    Assessment Request Confirmed
                  </h3>
                  <p className="text-sm text-[#64748B] max-w-md mx-auto">
                    Thank you, <span className="font-semibold text-[#1E293B]">{fullName}</span>.
                    A CareDocs clinical operations lead will reach out to{" "}
                    <span className="font-semibold text-[#1E293B]">{contact}</span>{" "}
                    regarding your <span className="font-semibold text-[#1E293B]">{careType}</span>{" "}
                    workflow.
                  </p>
                  <button
                    type="button"
                    onClick={() => {
                      setSubmitted(false);
                      setFullName("");
                      setContact("");
                    }}
                    className="mt-2 inline-flex items-center text-xs font-bold text-[#00A88F] hover:underline cursor-pointer"
                  >
                    Submit another assessment
                  </button>
                </div>
              ) : (
                <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label
                        htmlFor="elig-name"
                        className="block text-xs font-bold text-[#1E293B] mb-1.5"
                      >
                        Full Name *
                      </label>
                      <input
                        id="elig-name"
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Dr. Jordan Taylor"
                        className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm text-[#1E293B] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#00A88F] focus:border-[#00A88F]"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="elig-contact"
                        className="block text-xs font-bold text-[#1E293B] mb-1.5"
                      >
                        Work Email or Phone *
                      </label>
                      <input
                        id="elig-contact"
                        type="text"
                        required
                        value={contact}
                        onChange={(e) => setContact(e.target.value)}
                        placeholder="jtaylor@clinic.org"
                        className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm text-[#1E293B] placeholder:text-[#94A3B8] focus:outline-none focus:ring-2 focus:ring-[#00A88F] focus:border-[#00A88F]"
                      />
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor="elig-org"
                      className="block text-xs font-bold text-[#1E293B] mb-1.5"
                    >
                      Organization / Care Setting
                    </label>
                    <select
                      id="elig-org"
                      value={careType}
                      onChange={(e) => setCareType(e.target.value)}
                      className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm text-[#1E293B] bg-white focus:outline-none focus:ring-2 focus:ring-[#00A88F] focus:border-[#00A88F]"
                    >
                      <option>Multi-Specialty Outpatient Clinic</option>
                      <option>Primary Care &amp; Family Medicine</option>
                      <option>Hospital / Health System Department</option>
                      <option>Home Health &amp; Post-Acute Care</option>
                      <option>Behavioral Health &amp; Telehealth Group</option>
                    </select>
                  </div>

                  {/* Radio Toggle Buttons */}
                  <fieldset>
                    <legend className="block text-xs font-bold text-[#1E293B] mb-2">
                      Target Launch Timeline
                    </legend>
                    <div className="grid grid-cols-3 gap-2.5">
                      {[
                        { id: "immediate", label: "Immediate (7 Days)" },
                        { id: "30days", label: "Within 30 Days" },
                        { id: "exploring", label: "Just Exploring" },
                      ].map((opt) => {
                        const active = timeline === opt.id;
                        return (
                          <label
                            key={opt.id}
                            className={`flex items-center justify-center text-center px-3 py-2.5 rounded-xl border text-xs font-semibold cursor-pointer transition-all ${
                              active
                                ? "bg-[#0F2942] text-white border-[#0F2942]"
                                : "bg-[#F8FAFC] text-[#1E293B] border-[#E2E8F0] hover:border-[#00A88F]"
                            }`}
                          >
                            <input
                              type="radio"
                              name="timeline"
                              value={opt.id}
                              checked={active}
                              onChange={() =>
                                setTimeline(opt.id as "immediate" | "30days" | "exploring")
                              }
                              className="sr-only"
                            />
                            <span>{opt.label}</span>
                          </label>
                        );
                      })}
                    </div>
                  </fieldset>

                  <button
                    type="submit"
                    className="w-full py-3.5 px-6 rounded-xl bg-[#E05A47] hover:bg-[#C84836] text-white font-bold text-sm sm:text-base shadow-sm inline-flex items-center justify-center gap-2 transition-colors cursor-pointer"
                  >
                    <span>Check Eligibility &amp; Get Assessment</span>
                    <ArrowRight className="w-4 h-4" aria-hidden="true" />
                  </button>
                </form>
              )}
            </div>

            {/* Right Side: Coverage / Availability Search */}
            <div className="lg:col-span-5 flex flex-col justify-between text-white">
              <div>
                <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#5EEAD4]">
                  <MapPin className="w-4 h-4" aria-hidden="true" />
                  <span>Coverage &amp; Availability Locator</span>
                </div>
                <h3 className="font-display text-2xl font-bold text-white mt-2">
                  Verify Specialist Coverage in Your Region
                </h3>
                <p className="text-sm text-white/75 mt-2 leading-relaxed">
                  Search by city, state, or ZIP code—or select a region below to
                  view live specialist capacity and EHR launch timelines.
                </p>

                {/* Search Input */}
                <div className="mt-5 relative">
                  <label htmlFor="coverage-search" className="sr-only">
                    Search coverage by city, state, or ZIP
                  </label>
                  <Search
                    className="w-4 h-4 text-white/60 absolute left-4 top-1/2 -translate-y-1/2"
                    aria-hidden="true"
                  />
                  <input
                    id="coverage-search"
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Enter city, state (e.g. TX), or ZIP..."
                    className="w-full pl-11 pr-4 py-3.5 rounded-xl bg-white/10 border border-white/20 text-sm text-white placeholder:text-white/55 focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                  />
                </div>

                {/* Quick-Select Region Pills */}
                <div className="mt-4 flex flex-wrap gap-2">
                  {REGION_COVERAGES.map((region) => {
                    const isSelected =
                      !query.trim() && selectedRegion.id === region.id;
                    return (
                      <button
                        key={region.id}
                        type="button"
                        onClick={() => {
                          setQuery("");
                          setSelectedRegion(region);
                        }}
                        className={`px-3 py-1.5 rounded-full text-xs font-semibold transition-all cursor-pointer ${
                          isSelected
                            ? "bg-[#00A88F] text-white"
                            : "bg-white/10 text-white/85 hover:bg-white/20"
                        }`}
                      >
                        {region.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Live Availability Output Card */}
              <div className="mt-6 rounded-2xl bg-white/10 backdrop-blur-xs border border-white/15 p-5 space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-display font-bold text-base text-white">
                    {matchedRegion.label}
                  </span>
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#00A88F]/25 text-[#5EEAD4] text-xs font-semibold">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#5EEAD4]" />
                    Available Now
                  </span>
                </div>
                <div className="grid grid-cols-1 gap-2 text-xs text-white/80 pt-1">
                  <div className="flex justify-between border-b border-white/10 pb-1.5">
                    <span className="text-white/60">States Covered</span>
                    <span className="font-semibold text-white">{matchedRegion.states}</span>
                  </div>
                  <div className="flex justify-between border-b border-white/10 pb-1.5">
                    <span className="text-white/60">Capacity</span>
                    <span className="font-semibold text-[#5EEAD4]">
                      {matchedRegion.specialists}
                    </span>
                  </div>
                  <div className="flex justify-between border-b border-white/10 pb-1.5">
                    <span className="text-white/60">Go-Live Window</span>
                    <span className="font-semibold text-white">{matchedRegion.launchTime}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-white/60">EHR Ready</span>
                    <span className="font-semibold text-white">{matchedRegion.ehrSupport}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};
