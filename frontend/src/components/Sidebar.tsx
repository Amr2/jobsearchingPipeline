import { Briefcase, KanbanSquare, Moon, Play, Sun, Users } from "lucide-react";
import type { HealthResponse } from "../types";

export type NavTab = "pipeline" | "jobs" | "tracker" | "network";
export type Theme = "dark" | "light";

interface SidebarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  health: HealthResponse | null;
  onOpenProviders: () => void;
  jobsCount: number;
  runLive: boolean;
  theme: Theme;
  onToggleTheme: () => void;
}

const NAV: Array<{ id: NavTab; label: string; icon: typeof Play }> = [
  { id: "pipeline", label: "Pipeline", icon: Play },
  { id: "jobs", label: "Jobs", icon: Briefcase },
  { id: "tracker", label: "Tracker", icon: KanbanSquare },
  { id: "network", label: "Network", icon: Users },
];

export function Sidebar({
  activeTab,
  onSelectTab,
  health,
  onOpenProviders,
  jobsCount,
  runLive,
  theme,
  onToggleTheme,
}: SidebarProps) {
  const dbOk = health?.database === "connected";
  const providerReady = Boolean(health?.provider_ready ?? health?.gemini_configured);
  const providerName = health?.active_provider_name || "No provider";
  const modelName = health?.active_model || health?.gemini_model || "";
  const detectedCount = health?.detected_providers_count ?? 0;

  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="brand-mark" aria-hidden="true">
          <Briefcase size={14} strokeWidth={2.4} />
        </div>
        <span className="brand-name">Job Pipeline</span>
      </div>

      <nav className="nav-section" aria-label="Main">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            className={`nav-item ${activeTab === id ? "active" : ""}`}
            aria-current={activeTab === id ? "page" : undefined}
            onClick={() => onSelectTab(id)}
          >
            <Icon size={16} />
            {label}
            {id === "pipeline" && runLive && (
              <span className="dot dot-blue dot-pulse" style={{ marginLeft: "auto" }} title="Run in progress" />
            )}
            {id === "jobs" && jobsCount > 0 && <span className="nav-count">{jobsCount}</span>}
          </button>
        ))}
      </nav>

      <div className="sidebar-footer">
        <button
          type="button"
          className="status-row"
          onClick={onOpenProviders}
          title="Configure AI provider"
        >
          <span className={`dot ${providerReady ? "dot-green" : "dot-amber"}`} />
          <span className="status-text">
            <strong className="truncate">{providerReady ? providerName : "Connect AI provider"}</strong>
            <span className="subtle truncate">
              {providerReady
                ? modelName
                : detectedCount > 0
                  ? `${detectedCount} detected locally`
                  : "Required for ratings"}
            </span>
          </span>
        </button>

        <div className="status-row" title={health?.database_error || undefined}>
          <span className={`dot ${health ? (dbOk ? "dot-green" : "dot-red") : ""}`} />
          <span className="status-text">
            <span>{health ? (dbOk ? "Database connected" : "Database offline") : "Checking…"}</span>
          </span>
        </div>

        <button type="button" className="status-row" onClick={onToggleTheme}>
          {theme === "dark" ? <Sun size={14} /> : <Moon size={14} />}
          <span className="status-text">
            <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>
          </span>
        </button>
      </div>
    </aside>
  );
}
