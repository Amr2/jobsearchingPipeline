import { useEffect, useState } from "react";
import { BookOpen, ChevronRight, Loader2, Upload, Users } from "lucide-react";
import { api } from "../api/client";
import type { NetworkContact, NetworkMatchItem, PortedSkillInfo } from "../types";
import { EmptyState, ToastStack, errorText, useToasts } from "./ui";

interface NetworkAndSkillsViewProps {
  onSelectJob: (jobId: number) => void;
}

export function NetworkAndSkillsView({ onSelectJob }: NetworkAndSkillsViewProps) {
  const [contacts, setContacts] = useState<NetworkContact[]>([]);
  const [matches, setMatches] = useState<NetworkMatchItem[]>([]);
  const [skills, setSkills] = useState<PortedSkillInfo[]>([]);
  const [uploading, setUploading] = useState(false);
  const { toasts, push, dismiss } = useToasts();

  async function loadAll() {
    try {
      const [c, m, s] = await Promise.all([
        api.listContacts(),
        api.listNetworkMatches(),
        api.listSkills(),
      ]);
      setContacts(c);
      setMatches(m);
      setSkills(s);
    } catch (err) {
      push("error", errorText(err));
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function handleImportCSV(file: File) {
    setUploading(true);
    try {
      const res = await api.importContactsCSV(file);
      push("success", `Imported ${res.imported_count} contacts.`);
      await loadAll();
    } catch (err) {
      push("error", errorText(err));
    } finally {
      setUploading(false);
    }
  }

  return (
    <>
      <header className="page-header">
        <div>
          <h1 className="page-title">Network</h1>
          <p className="page-subtitle">
            {contacts.length} contacts · {matches.length} jobs with a warm connection
          </p>
        </div>
        <label className={`btn btn-primary ${uploading ? "disabled" : ""}`} style={{ cursor: "pointer" }}>
          {uploading ? <Loader2 size={14} className="spin" /> : <Upload size={14} />}
          {uploading ? "Importing…" : "Import Connections.csv"}
          <input
            type="file"
            accept=".csv"
            style={{ display: "none" }}
            disabled={uploading}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleImportCSV(f);
              e.target.value = "";
            }}
          />
        </label>
      </header>

      <div className="stack">
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">
                <Users size={16} />
                Warm connections
              </h2>
              <p className="card-desc">Matched jobs at companies where you know someone.</p>
            </div>
          </div>

          {matches.length === 0 ? (
            <EmptyState icon={<Users size={20} />} title="No warm connections yet">
              Export your connections from LinkedIn (Settings → Data privacy → Get a copy of your
              data), import <code>Connections.csv</code>, then run the pipeline.
            </EmptyState>
          ) : (
            <div className="card-body">
              <div className="list">
                {matches.map((m) => (
                  <button
                    key={m.job_id}
                    type="button"
                    className="list-item"
                    onClick={() => onSelectJob(m.job_id)}
                  >
                    <div className="list-item-main">
                      <div className="list-item-title">
                        {m.job_title} <span className="muted">at {m.company}</span>
                      </div>
                      <div className="list-item-sub">
                        {m.contacts
                          .map(
                            (c) =>
                              `${c.first_name} ${c.last_name}${c.position ? ` (${c.position})` : ""}`
                          )
                          .join(", ")}
                      </div>
                    </div>
                    <span className="pill">{m.contacts.length}</span>
                    <ChevronRight size={15} className="subtle" />
                  </button>
                ))}
              </div>
            </div>
          )}
        </section>

        <details className="card">
          <summary className="card-header">
            <div>
              <h2 className="card-title">
                <ChevronRight size={15} className="chev" />
                <BookOpen size={16} />
                Agent skills
              </h2>
              <p className="card-desc" style={{ marginLeft: 23 }}>
                {skills.length} skills in <code>.agents/skills/</code> guide the AI steps
              </p>
            </div>
          </summary>
          <div className="card-body">
            <div className="list">
              {skills.map((sk) => (
                <div key={sk.name} className="list-item" style={{ alignItems: "flex-start" }}>
                  <div className="skill-item list-item-main">
                    <span className="skill-name">{sk.name}</span>
                    <span className="small">{sk.description}</span>
                    <span className="subtle small">{sk.pipeline_integration}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </details>
      </div>

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </>
  );
}
