import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, HealthResponse, MetricsResponse } from "./api";
import { AppView, Header } from "./components/Header";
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
import { SettingsModal } from "./components/SettingsModal";
import { WorkspaceApp, WorkspaceTab } from "./components/workspace/WorkspaceApp";

export default function App() {
  const qc = useQueryClient();
  const [view, setView] = useState<AppView>("landing");
  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTab>("documents");
  const [modalMode, setModalMode] = useState<
    "eligibility" | "consultation" | "careers" | null
  >(null);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<HealthResponse>("/health"),
    refetchInterval: 15000,
    retry: false,
  });

  const metricsQuery = useQuery({
    queryKey: ["metrics"],
    queryFn: () => apiFetch<MetricsResponse>("/metrics"),
    enabled: healthQuery.data?.status === "ok",
    refetchInterval: 30000,
    retry: false,
  });

  const openWorkspaceOnTab = (tab: WorkspaceTab) => {
    setWorkspaceTab(tab);
    setView("workspace");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <div className="min-h-screen flex flex-col bg-white text-[#1E293B]">
      <Header
        activeView={view}
        onChangeView={(next) => {
          setView(next);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
        onOpenModal={setModalMode}
        onOpenSettings={() => setSettingsOpen(true)}
        health={healthQuery.data}
        healthError={healthQuery.isError}
      />

      <main className="flex-1">
        {view === "landing" ? (
          <>
            <HeroAndTicker
              onOpenModal={setModalMode}
              onOpenWorkspace={() => openWorkspaceOnTab("documents")}
              health={healthQuery.data}
              metrics={metricsQuery.data}
            />
            <ImpactBar />
            <CapabilitiesGrid
              onOpenModal={setModalMode}
              onOpenWorkspaceTab={openWorkspaceOnTab}
            />
            <ConversionLocator />
            <HumanPromise />
            <OnboardingSteps />
            <StoriesCarousel />
            <InsightsAndCareers onOpenModal={setModalMode} />
          </>
        ) : (
          <WorkspaceApp
            initialTab={workspaceTab}
            health={healthQuery.data}
            healthError={healthQuery.isError}
            metrics={metricsQuery.data}
            onOpenSettings={() => setSettingsOpen(true)}
          />
        )}
      </main>

      <FooterAndAssistant />

      <ActionModal mode={modalMode} onClose={() => setModalMode(null)} />

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSaved={() => {
          qc.invalidateQueries();
        }}
        health={healthQuery.data}
        healthError={healthQuery.isError}
        metrics={metricsQuery.data}
      />
    </div>
  );
}
