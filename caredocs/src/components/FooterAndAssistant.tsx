import React, { useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  Send,
  ShieldCheck,
  X,
} from "lucide-react";

export const FooterAndAssistant: React.FC = () => {
  const [newsletterEmail, setNewsletterEmail] = useState("");
  const [subscribed, setSubscribed] = useState(false);

  // Floating Live-Chat Widget State
  const [chatOpen, setChatOpen] = useState(false);
  const [chatInput, setChatInput] = useState("");
  const [messages, setMessages] = useState([
    {
      sender: "agent",
      text: "Hi there! I’m Maya from the CareDocs Care Concierge desk. Ask about EHR compatibility, pricing, or 7-day onboarding.",
    },
  ]);

  const handleSubscribe = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newsletterEmail.trim()) return;
    setSubscribed(true);
    setNewsletterEmail("");
  };

  const handleSendChat = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = chatInput.trim();
    if (!trimmed) return;
    setMessages((prev) => [
      ...prev,
      { sender: "user", text: trimmed },
      {
        sender: "agent",
        text: "Thanks for reaching out! A CareDocs specialist is reviewing your note—or call us anytime at (800) 555-0194 for immediate assistance.",
      },
    ]);
    setChatInput("");
  };

  return (
    <>
      <footer id="footer" className="bg-[#0F2942] text-white">
        {/* Newsletter Signup Strip */}
        <div className="border-b border-white/10 bg-[#091B2E]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
            <div>
              <h3 className="font-display text-lg sm:text-xl font-bold text-white">
                Monthly Clinical Operations &amp; Compliance Briefings
              </h3>
              <p className="text-sm text-white/70 mt-1">
                Practical CMS updates, prior-auth benchmarks, and zero spam.
              </p>
            </div>

            {subscribed ? (
              <div className="inline-flex items-center gap-2 px-4 py-3 rounded-xl bg-[#00A88F]/20 border border-[#00A88F]/40 text-sm font-semibold text-[#5EEAD4]">
                <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                <span>You’re subscribed to CareDocs Briefings.</span>
              </div>
            ) : (
              <form
                onSubmit={handleSubscribe}
                className="flex flex-col sm:flex-row gap-2.5 w-full lg:w-auto"
              >
                <label htmlFor="newsletter-email" className="sr-only">
                  Work email address
                </label>
                <input
                  id="newsletter-email"
                  type="email"
                  required
                  value={newsletterEmail}
                  onChange={(e) => setNewsletterEmail(e.target.value)}
                  placeholder="Enter your work email"
                  className="w-full sm:w-72 px-4 py-3 rounded-xl bg-white/10 border border-white/20 text-sm text-white placeholder:text-white/55 focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
                />
                <button
                  type="submit"
                  className="px-5 py-3 rounded-xl bg-[#00A88F] hover:bg-[#008A75] text-white text-sm font-bold inline-flex items-center justify-center gap-1.5 transition-colors cursor-pointer shrink-0"
                >
                  <span>Subscribe</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </button>
              </form>
            )}
          </div>
        </div>

        {/* 4-Column Footer */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-10">
            {/* Col 1: Brand Summary + Certifications */}
            <div className="space-y-4">
              <div className="flex items-center gap-2.5">
                <span className="w-9 h-9 rounded-xl bg-[#00A88F] flex items-center justify-center font-display font-extrabold text-white">
                  CD
                </span>
                <span className="font-display font-bold text-xl text-white">
                  Care<span className="text-[#00A88F]">Docs</span>
                </span>
              </div>
              <p className="text-sm text-white/75 leading-relaxed">
                Humanized operational trust for modern healthcare teams—combining
                clinical precision with reassuring patient-first hospitality.
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {["HIPAA", "SOC 2 Type II", "ISO 27001"].map((cert) => (
                  <span
                    key={cert}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-white/10 text-xs font-semibold text-white/90"
                  >
                    <ShieldCheck className="w-3.5 h-3.5 text-[#5EEAD4]" aria-hidden="true" />
                    {cert}
                  </span>
                ))}
              </div>
            </div>

            {/* Col 2: Quick Links */}
            <div>
              <h4 className="font-display font-bold text-sm uppercase tracking-wider text-white/90 mb-4">
                Quick Links
              </h4>
              <ul className="space-y-2.5 text-sm text-white/75">
                <li>
                  <a href="#top" className="hover:text-[#5EEAD4] transition-colors">
                    Home
                  </a>
                </li>
                <li>
                  <a href="#onboarding" className="hover:text-[#5EEAD4] transition-colors">
                    How It Works
                  </a>
                </li>
                <li>
                  <a href="#human-promise" className="hover:text-[#5EEAD4] transition-colors">
                    The Human Promise
                  </a>
                </li>
                <li>
                  <a href="#stories" className="hover:text-[#5EEAD4] transition-colors">
                    Client Stories
                  </a>
                </li>
                <li>
                  <a href="#careers" className="hover:text-[#5EEAD4] transition-colors">
                    Careers
                  </a>
                </li>
              </ul>
            </div>

            {/* Col 3: Services */}
            <div>
              <h4 className="font-display font-bold text-sm uppercase tracking-wider text-white/90 mb-4">
                Services
              </h4>
              <ul className="space-y-2.5 text-sm text-white/75">
                <li>
                  <a href="#capabilities" className="hover:text-[#5EEAD4] transition-colors">
                    01. Clinical Documentation
                  </a>
                </li>
                <li>
                  <a href="#capabilities" className="hover:text-[#5EEAD4] transition-colors">
                    02. Prior Authorization Ops
                  </a>
                </li>
                <li>
                  <a href="#capabilities" className="hover:text-[#5EEAD4] transition-colors">
                    03. 24/7 Care Coordination
                  </a>
                </li>
                <li>
                  <a href="#capabilities" className="hover:text-[#5EEAD4] transition-colors">
                    04. Provider Credentialing
                  </a>
                </li>
                <li>
                  <a href="#capabilities" className="hover:text-[#5EEAD4] transition-colors">
                    05. Revenue Integrity Audits
                  </a>
                </li>
              </ul>
            </div>

            {/* Col 4: Contact / HQ Info */}
            <div>
              <h4 className="font-display font-bold text-sm uppercase tracking-wider text-white/90 mb-4">
                Contact &amp; HQ
              </h4>
              <ul className="space-y-3 text-sm text-white/75">
                <li className="flex items-start gap-2.5">
                  <MapPin className="w-4 h-4 text-[#5EEAD4] shrink-0 mt-0.5" aria-hidden="true" />
                  <span>
                    400 Boylston Street, Suite 1200
                    <br />
                    Boston, MA 02116
                  </span>
                </li>
                <li className="flex items-center gap-2.5">
                  <Phone className="w-4 h-4 text-[#5EEAD4] shrink-0" aria-hidden="true" />
                  <a href="tel:+18005550194" className="hover:text-[#5EEAD4]">
                    (800) 555-0194
                  </a>
                </li>
                <li className="flex items-center gap-2.5">
                  <Mail className="w-4 h-4 text-[#5EEAD4] shrink-0" aria-hidden="true" />
                  <a href="mailto:care@caredocs.health" className="hover:text-[#5EEAD4]">
                    care@caredocs.health
                  </a>
                </li>
              </ul>
            </div>
          </div>

          <div className="mt-12 pt-8 border-t border-white/10 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-white/60">
            <p>© {new Date().getFullYear()} CareDocs Health Operations, Inc. All rights reserved.</p>
            <div className="flex items-center gap-6">
              <a href="#footer" className="hover:text-white">
                HIPAA Notice
              </a>
              <a href="#footer" className="hover:text-white">
                Privacy Policy
              </a>
              <a href="#footer" className="hover:text-white">
                Terms of Service
              </a>
            </div>
          </div>
        </div>
      </footer>

      {/* Bottom-Right Floating Live-Chat / Support Widget Pill */}
      <div className="fixed bottom-5 right-5 z-40">
        {chatOpen && (
          <div
            className="mb-3 w-80 sm:w-96 rounded-2xl bg-white border border-[#E2E8F0] shadow-2xl overflow-hidden"
            role="dialog"
            aria-label="CareDocs live support chat"
          >
            <div className="bg-[#0F2942] text-white px-4 py-3.5 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <span className="w-2.5 h-2.5 rounded-full bg-[#5EEAD4]" />
                <div>
                  <div className="font-display font-bold text-sm">
                    CareDocs Care Concierge
                  </div>
                  <div className="text-[11px] text-white/75">
                    Typically replies in under 1 min
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setChatOpen(false)}
                aria-label="Close live chat"
                className="p-1 rounded-lg text-white/75 hover:text-white hover:bg-white/10 cursor-pointer"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <div className="p-4 h-64 overflow-y-auto space-y-3 bg-[#F8FAFC]">
              {messages.map((msg, idx) => (
                <div
                  key={idx}
                  className={`flex ${
                    msg.sender === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  <div
                    className={`max-w-[82%] rounded-xl px-3.5 py-2.5 text-xs leading-relaxed ${
                      msg.sender === "user"
                        ? "bg-[#0F2942] text-white"
                        : "bg-white border border-[#E2E8F0] text-[#1E293B]"
                    }`}
                  >
                    {msg.text}
                  </div>
                </div>
              ))}
            </div>

            <form
              onSubmit={handleSendChat}
              className="p-3 bg-white border-t border-[#E2E8F0] flex items-center gap-2"
            >
              <label htmlFor="chat-input" className="sr-only">
                Type your question
              </label>
              <input
                id="chat-input"
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder="Ask about EHRs, pricing, or care..."
                className="flex-1 px-3 py-2 rounded-xl border border-[#CBD5E1] text-xs text-[#1E293B] focus:outline-none focus:ring-2 focus:ring-[#00A88F]"
              />
              <button
                type="submit"
                aria-label="Send message"
                className="p-2.5 rounded-xl bg-[#00A88F] hover:bg-[#008A75] text-white transition-colors cursor-pointer"
              >
                <Send className="w-4 h-4" aria-hidden="true" />
              </button>
            </form>
          </div>
        )}

        <button
          type="button"
          onClick={() => setChatOpen((v) => !v)}
          aria-expanded={chatOpen}
          className="inline-flex items-center gap-2.5 px-5 py-3 rounded-full bg-[#0F2942] hover:bg-[#00A88F] text-white font-semibold text-sm shadow-xl border border-white/15 transition-all cursor-pointer"
        >
          <span className="w-2 h-2 rounded-full bg-[#5EEAD4] animate-pulse" />
          <MessageSquare className="w-4 h-4" aria-hidden="true" />
          <span>Live Care Support</span>
        </button>
      </div>
    </>
  );
};
