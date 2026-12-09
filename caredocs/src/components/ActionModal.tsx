import React, { useState } from "react";
import { CheckCircle2, X } from "lucide-react";

interface ActionModalProps {
  mode: "eligibility" | "consultation" | "careers" | null;
  onClose: () => void;
}

const MODAL_CONTENT = {
  eligibility: {
    badge: "Eligibility & Readiness Check",
    title: "Verify Your Practice Eligibility",
    subtitle:
      "Tell us about your clinic or health system and receive a custom CareDocs rollout plan.",
    cta: "Submit Eligibility Request",
    selectLabel: "Primary EHR Platform",
    options: ["Epic", "Athenahealth", "eClinicalWorks", "Cerner / Oracle", "Other EHR"],
  },
  consultation: {
    badge: "1-on-1 Clinical Ops Briefing",
    title: "Book a Consultation",
    subtitle:
      "Meet with a CareDocs clinical director for a 20-minute workflow & ROI walkthrough.",
    cta: "Confirm Consultation",
    selectLabel: "Preferred Focus Area",
    options: [
      "Clinical Documentation & Charting",
      "Prior Authorization Automation",
      "24/7 Care Coordination Desk",
      "Credentialing & Revenue Audits",
    ],
  },
  careers: {
    badge: "CareDocs Clinical Careers",
    title: "Apply to Join Our Specialist Team",
    subtitle:
      "Remote-first roles for RNs, RHIAs, CPCs, and clinical documentation specialists.",
    cta: "Submit Application",
    selectLabel: "Primary Credential",
    options: ["RN / BSN", "RHIA / RHIT", "CPC / Medical Coder", "Care Coordinator"],
  },
};

export const ActionModal: React.FC<ActionModalProps> = ({ mode, onClose }) => {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [selection, setSelection] = useState("");
  const [done, setDone] = useState(false);

  if (!mode) return null;
  const copy = MODAL_CONTENT[mode];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !email.trim()) return;
    setDone(true);
  };

  const resetAndClose = () => {
    setDone(false);
    setName("");
    setEmail("");
    setSelection("");
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#0F2942]/55 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="action-modal-title"
    >
      <div className="bg-white rounded-2xl max-w-md w-full p-6 sm:p-8 shadow-2xl border border-[#E2E8F0]">
        <div className="flex items-start justify-between gap-4">
          <span className="px-3 py-1 rounded-full bg-[#00A88F]/12 text-[#00A88F] text-xs font-bold">
            {copy.badge}
          </span>
          <button
            type="button"
            onClick={resetAndClose}
            aria-label="Close dialog"
            className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {done ? (
          <div className="mt-6 text-center space-y-3 py-4">
            <div className="w-12 h-12 rounded-full bg-[#00A88F]/15 text-[#00A88F] flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6" aria-hidden="true" />
            </div>
            <h3 className="font-display text-xl font-bold text-[#0F2942]">
              Request Received
            </h3>
            <p className="text-sm text-[#64748B]">
              Thank you, <span className="font-semibold text-[#1E293B]">{name}</span>.
              We’ve sent confirmation details to{" "}
              <span className="font-semibold text-[#1E293B]">{email}</span>.
            </p>
            <button
              type="button"
              onClick={resetAndClose}
              className="mt-3 px-6 py-2.5 rounded-xl bg-[#0F2942] text-white text-sm font-semibold cursor-pointer"
            >
              Done
            </button>
          </div>
        ) : (
          <>
            <h3
              id="action-modal-title"
              className="font-display text-2xl font-bold text-[#0F2942] mt-4"
            >
              {copy.title}
            </h3>
            <p className="text-sm text-[#64748B] mt-1.5">{copy.subtitle}</p>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label
                  htmlFor="modal-name"
                  className="block text-xs font-bold text-[#1E293B] mb-1.5"
                >
                  Full Name *
                </label>
                <input
                  id="modal-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Alex Morgan"
                  className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                />
              </div>

              <div>
                <label
                  htmlFor="modal-email"
                  className="block text-xs font-bold text-[#1E293B] mb-1.5"
                >
                  Work Email *
                </label>
                <input
                  id="modal-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="alex@caredocs.health"
                  className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                />
              </div>

              <div>
                <label
                  htmlFor="modal-select"
                  className="block text-xs font-bold text-[#1E293B] mb-1.5"
                >
                  {copy.selectLabel}
                </label>
                <select
                  id="modal-select"
                  value={selection || copy.options[0]}
                  onChange={(e) => setSelection(e.target.value)}
                  className="w-full px-4 py-3 rounded-xl border border-[#CBD5E1] text-sm bg-white focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                >
                  {copy.options.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                className="w-full py-3.5 rounded-xl bg-[#0F2942] hover:bg-[#00A88F] text-white font-bold text-sm transition-colors cursor-pointer"
              >
                {copy.cta}
              </button>
            </form>
          </>
        )}
      </div>
    </div>
  );
};
