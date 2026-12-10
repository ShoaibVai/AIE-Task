import React, { useEffect, useState } from "react";
import {
  ArrowRight,
  ChevronDown,
  LayoutDashboard,
  Mail,
  Menu,
  Phone,
  Settings,
  ShieldCheck,
  X,
} from "lucide-react";
import { NAV_ITEMS } from "../data/caredocData";
import { HealthResponse } from "../api";

export type AppView = "landing" | "workspace";

interface HeaderProps {
  activeView: AppView;
  onChangeView: (view: AppView) => void;
  onOpenModal: (mode: "eligibility" | "consultation" | "careers") => void;
  onOpenSettings: () => void;
  health?: HealthResponse;
  healthError?: boolean;
}

export const Header: React.FC<HeaderProps> = ({
  activeView,
  onChangeView,
  onOpenModal,
  onOpenSettings,
  health,
  healthError,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [openDropdown, setOpenDropdown] = useState<string | null>(null);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setMobileOpen(false);
        setOpenDropdown(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const apiConnected = health?.status === "ok" && !healthError;

  const handleNavClick = (href: string) => {
    setOpenDropdown(null);
    setMobileOpen(false);
    if (activeView !== "landing") {
      onChangeView("landing");
      setTimeout(() => {
        const el = document.querySelector(href);
        el?.scrollIntoView({ behavior: "smooth" });
      }, 60);
    }
  };

  return (
    <header className="sticky top-0 z-50 w-full">
      {/* Utility Top Bar */}
      <div className="bg-[#0F2942] text-white/90 text-xs border-b border-white/10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-9 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 sm:gap-6">
            <a
              href="tel:+18005550194"
              className="inline-flex items-center gap-1.5 hover:text-[#00A88F] transition-colors"
            >
              <Phone className="w-3.5 h-3.5 text-[#00A88F]" aria-hidden="true" />
              <span>(800) 555-0194</span>
            </a>
            <a
              href="mailto:care@caredoc.health"
              className="hidden sm:inline-flex items-center gap-1.5 hover:text-[#00A88F] transition-colors"
            >
              <Mail className="w-3.5 h-3.5 text-[#00A88F]" aria-hidden="true" />
              <span>care@caredoc.health</span>
            </a>
          </div>

          <div className="flex items-center gap-4">
            <span className="hidden md:inline-flex items-center gap-1.5 text-white/80">
              <ShieldCheck className="w-3.5 h-3.5 text-[#00A88F]" aria-hidden="true" />
              <span>HIPAA &amp; SOC 2 Type II Certified Operations</span>
            </span>

            {/* Live Backend Status Pill */}
            <button
              type="button"
              onClick={onOpenSettings}
              title="Backend connection settings"
              className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-white/10 hover:bg-white/20 text-[11px] font-semibold transition-colors cursor-pointer"
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  apiConnected
                    ? "bg-[#5EEAD4] animate-pulse"
                    : "bg-[#F59E0B]"
                }`}
              />
              <span>{apiConnected ? "API Live" : "API Offline"}</span>
              <Settings className="w-3 h-3 text-white/70" aria-hidden="true" />
            </button>

            <div className="hidden sm:flex items-center gap-2" aria-label="Social media">
              <a
                href="#footer"
                aria-label="CareDoc on LinkedIn"
                className="w-5 h-5 rounded bg-white/10 hover:bg-[#00A88F] flex items-center justify-center transition-colors"
              >
                <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M19 3a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h14m-.5 15.5v-5.3a3.26 3.26 0 0 0-3.26-3.26c-.85 0-1.84.52-2.28 1.3v-1.11h-2.79v8.37h2.79v-4.93c0-.77.62-1.4 1.39-1.4a1.4 1.4 0 0 1 1.4 1.4v4.93h2.75M6.88 8.56a1.68 1.68 0 0 0 1.68-1.68c0-.93-.75-1.69-1.68-1.69a1.69 1.69 0 0 0-1.69 1.69c0 .93.76 1.68 1.69 1.68m1.39 9.94v-8.37H5.5v8.37h2.77z" />
                </svg>
              </a>
              <a
                href="#footer"
                aria-label="CareDoc on X"
                className="w-5 h-5 rounded bg-white/10 hover:bg-[#00A88F] flex items-center justify-center transition-colors"
              >
                <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24" aria-hidden="true">
                  <path d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z" />
                </svg>
              </a>
            </div>
          </div>
        </div>
      </div>

      {/* Main Sticky Navigation */}
      <div
        className={`bg-white/95 backdrop-blur-md border-b border-[#E2E8F0] transition-shadow duration-200 ${
          scrolled ? "shadow-sm" : ""
        }`}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-18 flex items-center justify-between gap-4">
          {/* Logo */}
          <button
            type="button"
            onClick={() => {
              onChangeView("landing");
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
            className="flex items-center gap-2.5 group focus:outline-none focus-visible:ring-2 focus-visible:ring-[#00A88F] rounded-lg cursor-pointer text-left"
          >
            <span className="w-10 h-10 rounded-xl bg-[#0F2942] flex items-center justify-center shadow-sm group-hover:bg-[#00A88F] transition-colors">
              <svg
                className="w-5 h-5 text-white"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14 2 14 8 20 8" />
                <path d="M12 18v-6" />
                <path d="M9 15h6" />
              </svg>
            </span>
            <div className="flex flex-col">
              <span className="font-display font-bold text-xl leading-none text-[#0F2942]">
                Care<span className="text-[#00A88F]">Doc</span>
              </span>
              <span className="text-[11px] font-medium text-[#64748B] tracking-wide mt-0.5">
                DOCUMENT INTELLIGENCE
              </span>
            </div>
          </button>

          {/* Desktop Nav Links */}
          <nav className="hidden lg:flex items-center gap-1" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => {
              const hasDropdown = Boolean(item.dropdown?.length);
              const isOpen = openDropdown === item.label;
              return (
                <div
                  key={item.label}
                  className="relative"
                  onMouseEnter={() => hasDropdown && setOpenDropdown(item.label)}
                  onMouseLeave={() => hasDropdown && setOpenDropdown(null)}
                >
                  <a
                    href={item.href}
                    onClick={() => handleNavClick(item.href)}
                    aria-expanded={hasDropdown ? isOpen : undefined}
                    className="inline-flex items-center gap-1 px-3 py-2 text-sm font-medium text-[#1E293B] hover:text-[#00A88F] rounded-lg hover:bg-[#F8FAFC] transition-colors"
                  >
                    <span>{item.label}</span>
                    {hasDropdown && (
                      <ChevronDown
                        className={`w-4 h-4 text-[#64748B] transition-transform duration-150 ${
                          isOpen ? "rotate-180 text-[#00A88F]" : ""
                        }`}
                        aria-hidden="true"
                      />
                    )}
                  </a>

                  {hasDropdown && isOpen && (
                    <div className="absolute left-0 top-full pt-2 w-80 z-50">
                      <div className="bg-white rounded-2xl border border-[#E2E8F0] shadow-xl p-2">
                        {item.dropdown!.map((sub) => (
                          <a
                            key={sub.label}
                            href={sub.href}
                            onClick={() => handleNavClick(sub.href)}
                            className="block px-3.5 py-2.5 rounded-xl hover:bg-[#F8FAFC] transition-colors group"
                          >
                            <div className="text-sm font-semibold text-[#0F2942] group-hover:text-[#00A88F] transition-colors">
                              {sub.label}
                            </div>
                            <div className="text-xs text-[#64748B] mt-0.5 leading-relaxed">
                              {sub.description}
                            </div>
                          </a>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </nav>

          {/* Desktop CTAs */}
          <div className="hidden lg:flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => onOpenModal("consultation")}
              className="px-4 py-2.5 text-sm font-semibold text-[#0F2942] border border-[#CBD5E1] rounded-xl hover:border-[#0F2942] hover:bg-[#F8FAFC] transition-all cursor-pointer"
            >
              Book Consultation
            </button>
            <button
              type="button"
              onClick={() =>
                onChangeView(activeView === "workspace" ? "landing" : "workspace")
              }
              className={`px-5 py-2.5 text-sm font-semibold text-white rounded-xl shadow-sm transition-all inline-flex items-center gap-1.5 cursor-pointer ${
                activeView === "workspace"
                  ? "bg-[#00A88F] hover:bg-[#008A75]"
                  : "bg-[#0F2942] hover:bg-[#00A88F]"
              }`}
            >
              <LayoutDashboard className="w-4 h-4" aria-hidden="true" />
              <span>{activeView === "workspace" ? "Overview Page" : "Open Workspace"}</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          {/* Mobile Menu Trigger */}
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation menu"
            aria-expanded={mobileOpen}
            className="lg:hidden p-2 rounded-xl border border-[#E2E8F0] text-[#0F2942] hover:bg-[#F8FAFC] transition-colors cursor-pointer"
          >
            <Menu className="w-6 h-6" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Mobile Slide-Over Drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div
            className="fixed inset-0 bg-[#0F2942]/40 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <div className="fixed inset-y-0 right-0 w-full max-w-sm bg-white shadow-2xl flex flex-col justify-between p-6 overflow-y-auto">
            <div>
              <div className="flex items-center justify-between pb-5 border-b border-[#E2E8F0]">
                <span className="font-display font-bold text-xl text-[#0F2942]">
                  Care<span className="text-[#00A88F]">Doc</span>
                </span>
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation menu"
                  className="p-2 rounded-lg text-[#64748B] hover:bg-[#F8FAFC] hover:text-[#0F2942] cursor-pointer"
                >
                  <X className="w-5 h-5" aria-hidden="true" />
                </button>
              </div>

              <div className="mt-6 space-y-2">
                {NAV_ITEMS.map((item) => (
                  <div key={item.label} className="border-b border-[#F1F5F9] pb-2">
                    <a
                      href={item.href}
                      onClick={() => handleNavClick(item.href)}
                      className="block py-2.5 text-base font-semibold text-[#0F2942] hover:text-[#00A88F]"
                    >
                      {item.label}
                    </a>
                    {item.dropdown && (
                      <div className="pl-3 space-y-1.5 pb-2">
                        {item.dropdown.map((sub) => (
                          <a
                            key={sub.label}
                            href={sub.href}
                            onClick={() => handleNavClick(sub.href)}
                            className="block py-1 text-sm text-[#64748B] hover:text-[#00A88F]"
                          >
                            {sub.label}
                          </a>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>

            <div className="pt-6 space-y-3 border-t border-[#E2E8F0]">
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  onOpenModal("consultation");
                }}
                className="w-full py-3 text-sm font-semibold text-[#0F2942] border border-[#CBD5E1] rounded-xl hover:bg-[#F8FAFC] cursor-pointer"
              >
                Book Consultation
              </button>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  onChangeView(activeView === "workspace" ? "landing" : "workspace");
                }}
                className="w-full py-3 text-sm font-semibold text-white bg-[#0F2942] hover:bg-[#00A88F] rounded-xl cursor-pointer"
              >
                {activeView === "workspace" ? "Back to Overview" : "Open Live Workspace"}
              </button>
            </div>
          </div>
        </div>
      )}
    </header>
  );
};
