import { useEffect, useState } from "react";
import { AlertCircle, Check, CheckCircle2, Cloud, Loader2, RefreshCw, Search, Terminal, X } from "lucide-react";
import { api } from "../api/client";
import type { ProviderInfo, ProvidersOverview, ProviderTestResponse } from "../types";
import { ErrorBanner, useOverlay } from "./ui";

interface ProvidersModalProps {
  open: boolean;
  onClose: () => void;
  onUpdated: () => void;
}

export function ProvidersModal({ open, onClose, onUpdated }: ProvidersModalProps) {
  const [overview, setOverview] = useState<ProvidersOverview | null>(null);
  const [selectedId, setSelectedId] = useState<string>("antigravity_cli");
  const [selectedModel, setSelectedModel] = useState<string>("");
  const [modelSearch, setModelSearch] = useState<string>("");
  const [apiKey, setApiKey] = useState<string>("");
  const [baseUrl, setBaseUrl] = useState<string>("");
  const [cliPath, setCliPath] = useState<string>("");

  const [scanning, setScanning] = useState(false);
  const [refreshingModels, setRefreshingModels] = useState(false);
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<ProviderTestResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  function syncDraftFromProvider(p: ProviderInfo, activeId: string, activeModel: string) {
    setSelectedId(p.id);
    setSelectedModel(p.id === activeId && activeModel ? activeModel : p.default_model);
    setBaseUrl(p.base_url || "");
    setCliPath(p.executable_path || "");
    setApiKey("");
    setModelSearch("");
    setTestResult(null);
    setError(null);
  }

  useEffect(() => {
    if (!open) return;
    api
      .getProviders()
      .then((res) => {
        setOverview(res);
        const current =
          res.providers.find((p) => p.id === res.active_provider_id) || res.providers[0];
        if (current) {
          syncDraftFromProvider(current, res.active_provider_id, res.active_model);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [open]);

  useOverlay(open, onClose);

  if (!open) return null;

  const selectedProvider =
    overview?.providers.find((p) => p.id === selectedId) || overview?.providers[0] || null;

  const localProviders = (overview?.providers || []).filter(
    (p) => p.kind === "local_cli" || p.kind === "local_service"
  );
  const cloudProviders = (overview?.providers || []).filter((p) => p.kind === "cloud_api");

  const filteredModels = (selectedProvider?.models || []).filter((m) => {
    const q = modelSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      m.id.toLowerCase().includes(q) ||
      m.label.toLowerCase().includes(q) ||
      m.family.toLowerCase().includes(q) ||
      m.tier.toLowerCase().includes(q)
    );
  });

  async function handleRescanLocal() {
    setScanning(true);
    setError(null);
    try {
      const res = await api.detectProviders();
      setOverview(res);
      const updatedSelected = res.providers.find((p) => p.id === selectedId);
      if (updatedSelected) {
        setCliPath(updatedSelected.executable_path || "");
        setBaseUrl(updatedSelected.base_url || "");
      }
      onUpdated();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setScanning(false);
    }
  }

  async function handleRefreshModels() {
    if (!selectedProvider) return;
    setRefreshingModels(true);
    setError(null);
    try {
      if (apiKey.trim() || baseUrl.trim() || cliPath.trim()) {
        const res = await api.selectProvider({
          provider_id: selectedProvider.id,
          model: selectedModel || selectedProvider.default_model,
          api_key: apiKey.trim() || null,
          base_url: baseUrl.trim() || null,
          cli_path: cliPath.trim() || null,
        });
        setOverview(res);
        setApiKey("");
      }
      const updated = await api.refreshProviderModels(selectedProvider.id);
      setOverview((prev) =>
        prev
          ? {
              ...prev,
              providers: prev.providers.map((p) => (p.id === updated.id ? updated : p)),
            }
          : prev
      );
      if (updated.models.length > 0 && !updated.models.some((m) => m.id === selectedModel)) {
        setSelectedModel(updated.models[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setRefreshingModels(false);
    }
  }

  async function handleTest() {
    if (!selectedProvider) return;
    setTesting(true);
    setError(null);
    setTestResult(null);
    try {
      const res = await api.selectProvider({
        provider_id: selectedProvider.id,
        model: selectedModel.trim() || selectedProvider.default_model,
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
        cli_path: cliPath.trim() || null,
      });
      setOverview(res);
      setApiKey("");
      onUpdated();

      const testRes = await api.testProviderConnection({
        provider_id: selectedProvider.id,
        model: selectedModel.trim() || selectedProvider.default_model,
      });
      setTestResult(testRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setTesting(false);
    }
  }

  async function handleConnect() {
    if (!selectedProvider) return;
    setSaving(true);
    setError(null);
    try {
      const res = await api.selectProvider({
        provider_id: selectedProvider.id,
        model: selectedModel.trim() || selectedProvider.default_model,
        api_key: apiKey.trim() || null,
        base_url: baseUrl.trim() || null,
        cli_path: cliPath.trim() || null,
      });
      setOverview(res);
      setApiKey("");
      onUpdated();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  function providerDot(p: ProviderInfo) {
    if (overview?.active_provider_id === p.id && p.ready) return "dot-green";
    if (p.ready) return "dot-blue";
    if (p.detected) return "dot-amber";
    return "";
  }

  function providerStatus(p: ProviderInfo) {
    if (overview?.active_provider_id === p.id) return p.ready ? "In use" : "Selected · not ready";
    if (p.kind === "cloud_api") return p.ready ? "Key saved" : "Needs API key";
    return p.ready ? "Ready" : p.detected ? "Detected" : "Not found";
  }

  const renderProvider = (p: ProviderInfo) => (
    <button
      key={p.id}
      type="button"
      className={`provider-item ${selectedId === p.id ? "selected" : ""}`}
      onClick={() =>
        syncDraftFromProvider(p, overview?.active_provider_id || "", overview?.active_model || "")
      }
    >
      <span className={`dot ${providerDot(p)}`} />
      <span className="provider-item-text">
        <span className="provider-item-name truncate">{p.name}</span>
        <span className="provider-item-status truncate">{providerStatus(p)}</span>
      </span>
    </button>
  );

  return (
    <div className="overlay modal-backdrop" onMouseDown={onClose}>
      <div
        className="modal-card modal-card-wide"
        role="dialog"
        aria-modal="true"
        aria-label="AI provider"
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="modal-header">
          <div>
            <h2 className="modal-title">AI provider</h2>
            <p className="card-desc">Used for parsing, rating, tailoring and cover letters.</p>
          </div>
          <div className="row row-nowrap" style={{ gap: 4 }}>
            <button
              type="button"
              className="btn btn-sm btn-ghost"
              onClick={handleRescanLocal}
              disabled={scanning}
            >
              <RefreshCw size={13} className={scanning ? "spin" : ""} />
              {scanning ? "Scanning…" : "Rescan"}
            </button>
            <button
              type="button"
              className="btn btn-sm btn-ghost btn-icon"
              onClick={onClose}
              aria-label="Close"
              title="Close (Esc)"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        <div className="provider-layout">
          <div className="provider-list">
            <div className="provider-group-label">
              <Terminal size={12} />
              On this machine
            </div>
            {localProviders.map(renderProvider)}

            <div className="provider-group-label">
              <Cloud size={12} />
              Cloud API
            </div>
            {cloudProviders.map(renderProvider)}

            {!overview && !error && (
              <div className="empty" style={{ padding: 24 }}>
                <Loader2 size={18} className="spin" />
              </div>
            )}
          </div>

          {selectedProvider ? (
            <div className="provider-detail">
              <div>
                <div className="row row-between">
                  <h3 style={{ fontSize: 16 }}>{selectedProvider.name}</h3>
                  <span
                    className={`pill ${
                      selectedProvider.ready
                        ? "pill-green"
                        : selectedProvider.detected
                          ? "pill-amber"
                          : ""
                    }`}
                  >
                    {selectedProvider.status_text}
                  </span>
                </div>
                {(selectedProvider.auth_detail || selectedProvider.install_hint) && (
                  <p className="card-desc" style={{ marginTop: 4 }}>
                    {selectedProvider.auth_detail || selectedProvider.install_hint}
                  </p>
                )}
              </div>

              {selectedProvider.kind === "local_cli" && (
                <div className="field">
                  <label htmlFor="cli-path-input">Executable path</label>
                  <input
                    id="cli-path-input"
                    className="input"
                    placeholder={selectedProvider.install_hint}
                    value={cliPath}
                    onChange={(e) => setCliPath(e.target.value)}
                    spellCheck={false}
                  />
                  <span className="field-hint">Filled in automatically when found.</span>
                </div>
              )}

              {selectedProvider.kind === "cloud_api" && (
                <div className={selectedProvider.id === "openai_api" ? "grid-2-tight" : ""}>
                  <div className="field">
                    <label htmlFor="provider-api-key">API key</label>
                    <input
                      id="provider-api-key"
                      type="password"
                      className="input"
                      autoComplete="off"
                      placeholder={
                        selectedProvider.masked_key
                          ? `Saved: ${selectedProvider.masked_key}`
                          : "Paste your API key"
                      }
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                    />
                  </div>
                  {selectedProvider.id === "openai_api" && (
                    <div className="field">
                      <label htmlFor="provider-base-url">Base URL</label>
                      <input
                        id="provider-base-url"
                        className="input"
                        placeholder="https://api.openai.com/v1"
                        value={baseUrl}
                        onChange={(e) => setBaseUrl(e.target.value)}
                        spellCheck={false}
                      />
                    </div>
                  )}
                </div>
              )}

              {selectedProvider.id === "ollama" && (
                <div className="field">
                  <label htmlFor="ollama-url-input">Server URL</label>
                  <input
                    id="ollama-url-input"
                    className="input"
                    placeholder="http://localhost:11434"
                    value={baseUrl}
                    onChange={(e) => setBaseUrl(e.target.value)}
                    spellCheck={false}
                  />
                </div>
              )}

              <div className="field">
                <div className="row row-between">
                  <span className="field-label">
                    Model{" "}
                    <span className="subtle">· {selectedProvider.models.length} available</span>
                  </span>
                  <button
                    type="button"
                    className="btn btn-sm btn-ghost"
                    onClick={handleRefreshModels}
                    disabled={refreshingModels}
                  >
                    <RefreshCw size={12} className={refreshingModels ? "spin" : ""} />
                    {refreshingModels ? "Refreshing…" : "Fetch latest"}
                  </button>
                </div>

                <div className="input-icon" style={{ flex: "none" }}>
                  <Search size={14} />
                  <input
                    className="input"
                    placeholder="Search models"
                    value={modelSearch}
                    onChange={(e) => setModelSearch(e.target.value)}
                    aria-label="Search models"
                  />
                </div>

                <div className="model-scroll" role="listbox" aria-label="Models">
                  {filteredModels.map((m) => {
                    const sel = selectedModel === m.id;
                    return (
                      <button
                        key={m.id}
                        type="button"
                        role="option"
                        aria-selected={sel}
                        className={`model-option ${sel ? "selected" : ""}`}
                        onClick={() => setSelectedModel(m.id)}
                      >
                        <div style={{ minWidth: 0 }}>
                          <div className="model-option-label truncate">{m.label}</div>
                          <div className="model-option-id truncate">{m.id}</div>
                        </div>
                        <div className="row row-nowrap" style={{ gap: 6 }}>
                          {m.tier && <span className="tag">{m.tier}</span>}
                          {m.live_discovered && <span className="pill pill-green">Live</span>}
                          <Check size={15} className="check" style={{ visibility: sel ? "visible" : "hidden" }} />
                        </div>
                      </button>
                    );
                  })}
                  {filteredModels.length === 0 && (
                    <div className="subtle small" style={{ padding: 14, textAlign: "center" }}>
                      No models match. You can type a model ID below.
                    </div>
                  )}
                </div>
              </div>

              <div className="field">
                <label htmlFor="selected-model-slug">Model ID</label>
                <input
                  id="selected-model-slug"
                  className="input"
                  style={{ fontFamily: "var(--mono)", fontSize: 12.5 }}
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  spellCheck={false}
                />
              </div>

              {error && <ErrorBanner message={error} onClose={() => setError(null)} />}
              {testResult && (
                <div
                  className={`banner ${testResult.ok ? "banner-success" : "banner-error"}`}
                  style={{ marginBottom: 0 }}
                >
                  {testResult.ok ? <CheckCircle2 size={15} /> : <AlertCircle size={15} />}
                  <div className="banner-body">{testResult.message}</div>
                  {testResult.latency_ms !== null && (
                    <span className="subtle tabular">{testResult.latency_ms} ms</span>
                  )}
                </div>
              )}

              <div className="provider-detail-footer">
                <button
                  type="button"
                  className="btn"
                  onClick={handleTest}
                  disabled={testing || saving || !selectedModel.trim()}
                >
                  {testing && <Loader2 size={14} className="spin" />}
                  {testing ? "Testing…" : "Test"}
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={handleConnect}
                  disabled={saving || !selectedModel.trim()}
                >
                  {saving && <Loader2 size={14} className="spin" />}
                  {saving ? "Saving…" : "Use this provider"}
                </button>
              </div>
            </div>
          ) : (
            <div className="provider-detail">{error && <ErrorBanner message={error} />}</div>
          )}
        </div>
      </div>
    </div>
  );
}
