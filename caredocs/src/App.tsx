import { useState } from "react";
import { Header } from "./components/Header";
import { HeroAndTicker } from "./components/HeroAndTicker";
import { ImpactBar } from "./components/ImpactBar";
import { CapabilitiesGrid } from "./components/CapabilitiesGrid";
import { ConversionLocator } from "./components/ConversionLocator";
import { HumanPromise } from "./components/HumanPromise";
import { OnboardingSteps } from "./components/OnboardingSteps";
import { StoriesCarousel } from "./components/StoriesCarousel";
import { InsightsAndCareers } from "./components/InsightsAndCareers";
import { FooterAndAssistant } from "./components/FooterAndAssistant";
import { ActionModal } from "./components/ActionModal";

export default function App() {
  const [modalMode, setModalMode] = useState<
    "eligibility" | "consultation" | "careers" | null
  >(null);

  return (
    <div className="min-h-screen flex flex-col bg-white text-[#1E293B]">
      <Header onOpenModal={setModalMode} />

      <main className="flex-1">
        <HeroAndTicker onOpenModal={setModalMode} />
        <ImpactBar />
        <CapabilitiesGrid onOpenModal={setModalMode} />
        <ConversionLocator />
        <HumanPromise />
        <OnboardingSteps />
        <StoriesCarousel />
        <InsightsAndCareers onOpenModal={setModalMode} />
      </main>

      <FooterAndAssistant />

      <ActionModal mode={modalMode} onClose={() => setModalMode(null)} />
    </div>
  );
}
