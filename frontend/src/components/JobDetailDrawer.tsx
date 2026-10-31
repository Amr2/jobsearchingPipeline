import { useEffect, useState } from "react";
import type { CSSProperties } from "react";
import {
  Copy,
  Download,
  ExternalLink,
  FileText,
  Loader2,
  Mail,
  RefreshCw,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import type { ApplicationStatus, JobDetail } from "../types";
import { EmptyState, ErrorBanner, ToastStack, errorText, scoreTone, titleCase, useOverlay, useToasts } from "./ui";

interface JobDetailDrawerProps {
  jobId: number | null;
  onClose: () => void;
  onChanged: () => void;
}

type DrawerTab = "ats" | "resume" | "cover" | "jd";

const STATUSES: ApplicationStatus[] = [
  "discovered",
  "shortlisted",
  "tailored",
  "applied",
  "interviewing",
  "offer",
  "rejected",
];

const RING_COLOR: Record<string, string> = {
  green: "var(--green)",
  blue: "var(--accent)",
  amber: "var(--amber)",
  red: "var(--red)",
};

function slug(s: string) {
  return s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "job";
}

export function JobDetailDrawer({ jobId, onClose, onChanged }: JobDetailDrawerProps) {
  const [detail, setDetail] = useState<JobDetail | null>(null);
  const [tab, setTab] = useState<DrawerTab>("ats");
  const [loading, setLoading] = useState(false);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [resumeFormat, setResumeFormat] = useState<"auto" | "latex" | "markdown">("auto");
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("discovered");
  const [error, setError] = useState<string | null>(null);
  const { toasts, push, dismiss } = useToasts();

  useOverlay(jobId !== null, onClose);

  async function load(id: number) {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getJobDetail(id);
      setDetail(data);
      setStatus(data.application?.status || "discovered");
      setNotes(data.application?.notes || "");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (jobId !== null) {
      setTab("ats");
      setDetail(null);
      load(jobId);
    } else {
      setDetail(null);
    }
  }, [jobId]);

  if (jobId === null) return null;

  async function handleAction(kind: "eval" | "resume" | "cover") {
    if (!detail) return;
    setBusyAction(kind);
    setError(null);
    try {
      if (kind === "eval") {
        await api.evaluateJobATS(detail.id);
      } else if (kind === "resume") {
        await api.tailorResume(detail.id, resumeFormat);
        setTab("resume");
      } else {
        await api.coverLetter(detail.id);
        setTab("cover");
      }
      await load(detail.id);
      onChanged();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function handleSaveTracker() {
    if (!detail) return;
    setBusyAction("tracker");
    setError(null);
    try {
      await api.updateApplication(detail.id, { status, notes });
      await load(detail.id);
      onChanged();
      push("success", "Tracker updated.");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusyAction(null);
    }
  }

  async function copyText(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      push("success", "Copied to clipboard.");
    } catch {
      push("error", "Couldn't access the clipboard.");
    }
  }

  function downloadText(filename: string, text: string) {
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  const ev = detail?.latest_evaluation;
  const tailoredResume = detail?.artifacts.find((a) => a.artifact_type === "tailored_resume");
  const coverLetter = detail?.artifacts.find((a) => a.artifact_type === "cover_letter");
  const resumeIsTex = tailoredResume?.metadata_json?.output_format === "latex";
  const tone = ev ? scoreTone(ev.overall_score) : "blue";
  const busy = busyAction !== null;
  const trackerDirty =
    detail !== null &&
    (!detail.application ||
      status !== detail.application.status ||
      notes !== (detail.application.notes || ""));

  return (
    <>
    <div className="overlay drawer-backdrop" onMouseDown={onClose}>
      <aside
        className="drawer-panel"
        role="dialog"
        aria-modal="true"
        aria-label={detail?.title || "Job details"}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="drawer-header">
          <div className="row row-nowrap row-between" style={{ alignItems: "flex-start" }}>
            <div style={{ minWidth: 0 }}>
              <h2 className="drawer-title">{detail?.title || (loading ? "Loading…" : "Job")}</h2>
              {detail && (
                <div className="drawer-meta">
                  <span>{detail.company}</span>
                  <span className="sep">·</span>
                  <span>{detail.location || (detail.is_remote ? "Remote" : "Location not listed")}</span>
                  {detail.salary_text && (
                    <>
                      <span className="sep">·</span>
                      <span>{detail.salary_text}</span>
                    </>
                  )}
                  {detail.is_remote && detail.location && <span className="pill pill-green">Remote</span>}
                </div>
              )}
            </div>
            <div className="row row-nowrap" style={{ gap: 4 }}>
              {detail && (
                <a href={detail.url} target="_blank" rel="noreferrer" className="btn btn-sm">
                  <ExternalLink size={13} />
                  Posting
                </a>
              )}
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

          {detail && (
            <div className="tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={tab === "ats"}
                className={`tab ${tab === "ats" ? "active" : ""}`}
                onClick={() => setTab("ats")}
              >
                Analysis
                {ev && <span className="tab-count">{Math.round(ev.overall_score)}</span>}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "resume"}
                className={`tab ${tab === "resume" ? "active" : ""}`}
                onClick={() => setTab("resume")}
              >
                Resume
                {tailoredResume && <span className="dot dot-green" />}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "cover"}
                className={`tab ${tab === "cover" ? "active" : ""}`}
                onClick={() => setTab("cover")}
              >
                Cover letter
                {coverLetter && <span className="dot dot-green" />}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={tab === "jd"}
                className={`tab ${tab === "jd" ? "active" : ""}`}
                onClick={() => setTab("jd")}
              >
                Description &amp; status
              </button>
            </div>
          )}
        </div>

        <div className="drawer-body">
          {error && <ErrorBanner message={error} onClose={() => setError(null)} />}

          {loading && !detail && (
            <div className="empty">
              <Loader2 size={20} className="spin" />
            </div>
          )}

          {detail && tab === "ats" && (
            <div className="stack">
              {ev ? (
                <>
                  <div className="card">
                    <div className="card-body">
                      <div className="score-hero">
                        <div
                          className="score-ring"
                          style={
                            {
                              "--val": Math.round(ev.overall_score),
                              "--ring": RING_COLOR[tone],
                            } as CSSProperties
                          }
                        >
                          <span>{Math.round(ev.overall_score)}</span>
                        </div>
                        <div style={{ minWidth: 0, flex: 1 }}>
                          <div className="row" style={{ marginBottom: 6 }}>
                            <span className={`pill pill-${tone}`}>{titleCase(ev.recommendation)}</span>
                            <span className="subtle small">Rated by {ev.model_used}</span>
                          </div>
                          <p style={{ margin: 0, fontSize: 13.5 }}>{ev.rationale}</p>
                        </div>
                      </div>

                      <hr className="divider" style={{ margin: "18px 0" }} />

                      <div className="metric-grid">
                        {(
                          [
                            ["Keywords", ev.ats_keyword_score],
                            ["Skills", ev.skills_match_score],
                            ["Experience", ev.experience_match_score],
                            ["Readability", ev.ats_readability_score],
                          ] as const
                        ).map(([label, val]) => {
                          const v = Math.max(0, Math.min(100, Math.round(Number(val))));
                          return (
                            <div key={label}>
                              <div className="metric-head">
                                <span>{label}</span>
                                <strong>{v}</strong>
                              </div>
                              <div className="bar-track">
                                <div className={`bar-fill ${scoreTone(v) === "blue" ? "" : scoreTone(v)}`} style={{ width: `${v}%` }} />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  </div>

                  {(ev.strengths.length > 0 || ev.gaps.length > 0) && (
                    <div className="grid-2">
                      <div>
                        <p className="section-label">Strengths</p>
                        {ev.strengths.length > 0 ? (
                          <ul className="bullets green">
                            {ev.strengths.map((s, i) => (
                              <li key={i}>{s}</li>
                            ))}
                          </ul>
                        ) : (
                          <span className="subtle small">None listed</span>
                        )}
                      </div>
                      <div>
                        <p className="section-label">Gaps</p>
                        {ev.gaps.length > 0 ? (
                          <ul className="bullets red">
                            {ev.gaps.map((g, i) => (
                              <li key={i}>{g}</li>
                            ))}
                          </ul>
                        ) : (
                          <span className="subtle small">None listed</span>
                        )}
                      </div>
                    </div>
                  )}

                  <div className="grid-2">
                    <div>
                      <p className="section-label">Matched keywords · {ev.matched_keywords.length}</p>
                      <div className="tag-list">
                        {ev.matched_keywords.map((kw) => (
                          <span key={kw} className="tag tag-green">
                            {kw}
                          </span>
                        ))}
                        {ev.matched_keywords.length === 0 && <span className="subtle small">None</span>}
                      </div>
                    </div>
                    <div>
                      <p className="section-label">Missing keywords · {ev.missing_keywords.length}</p>
                      <div className="tag-list">
                        {ev.missing_keywords.map((kw) => (
                          <span key={kw} className="tag tag-red">
                            {kw}
                          </span>
                        ))}
                        {ev.missing_keywords.length === 0 && <span className="subtle small">None</span>}
                      </div>
                    </div>
                  </div>

                  {ev.suggestions.length > 0 && (
                    <div>
                      <p className="section-label">Suggestions</p>
                      <ul className="bullets">
                        {ev.suggestions.map((s, idx) => (
                          <li key={idx}>{s}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {ev.formatting_issues.length > 0 && (
                    <div>
                      <p className="section-label">Formatting warnings</p>
                      <ul className="bullets amber">
                        {ev.formatting_issues.map((w, idx) => (
                          <li key={idx}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      style={{ marginLeft: -10 }}
                      onClick={() => handleAction("eval")}
                      disabled={busy}
                    >
                      {busyAction === "eval" ? (
                        <Loader2 size={13} className="spin" />
                      ) : (
                        <RefreshCw size={13} />
                      )}
                      {busyAction === "eval" ? "Rating…" : "Rate again"}
                    </button>
                  </div>
                </>
              ) : (
                <div className="card">
                  <EmptyState
                    icon={<Sparkles size={20} />}
                    title="Not rated yet"
                    action={
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={() => handleAction("eval")}
                        disabled={busy}
                      >
                        {busyAction === "eval" ? (
                          <Loader2 size={14} className="spin" />
                        ) : (
                          <Sparkles size={14} />
                        )}
                        {busyAction === "eval" ? "Rating…" : "Rate this job"}
                      </button>
                    }
                  >
                    Score how well your resume fits this job and see what's missing.
                  </EmptyState>
                </div>
              )}

              {detail.warm_contacts.length > 0 && (
                <div>
                  <p className="section-label">
                    <Users size={12} style={{ verticalAlign: -1, marginRight: 5 }} />
                    People you know at {detail.company}
                  </p>
                  <div className="list">
                    {detail.warm_contacts.map((c) => (
                      <div key={c.id} className="list-item">
                        <div className="list-item-main">
                          <div className="list-item-title">
                            {c.first_name} {c.last_name}
                          </div>
                          {c.position && <div className="list-item-sub">{c.position}</div>}
                        </div>
                        {c.profile_url && (
                          <a
                            href={c.profile_url}
                            target="_blank"
                            rel="noreferrer"
                            className="btn btn-sm btn-ghost"
                          >
                            Profile
                            <ExternalLink size={12} />
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {detail && tab === "resume" && (
            <div className="stack">
              <div className="row row-between">
                <div className="row">
                  <select
                    className="select select-sm"
                    style={{ width: "auto" }}
                    value={resumeFormat}
                    onChange={(e) => setResumeFormat(e.target.value as typeof resumeFormat)}
                    aria-label="Output format"
                  >
                    <option value="auto">Same format as my resume</option>
                    <option value="latex">LaTeX (.tex)</option>
                    <option value="markdown">Markdown (.md)</option>
                  </select>
                  <button
                    type="button"
                    className={`btn btn-sm ${tailoredResume ? "" : "btn-primary"}`}
                    onClick={() => handleAction("resume")}
                    disabled={busy}
                  >
                    {busyAction === "resume" ? (
                      <Loader2 size={13} className="spin" />
                    ) : (
                      <Sparkles size={13} />
                    )}
                    {busyAction === "resume"
                      ? "Tailoring…"
                      : tailoredResume
                        ? "Regenerate"
                        : "Tailor resume"}
                  </button>
                </div>
                {tailoredResume && (
                  <div className="row" style={{ gap: 4 }}>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={() => copyText(tailoredResume.content_markdown)}
                    >
                      <Copy size={13} />
                      Copy
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={() =>
                        downloadText(
                          `${slug(detail.company)}-resume.${resumeIsTex ? "tex" : "md"}`,
                          tailoredResume.content_markdown
                        )
                      }
                    >
                      <Download size={13} />
                      .{resumeIsTex ? "tex" : "md"}
                    </button>
                  </div>
                )}
              </div>

              {tailoredResume ? (
                <>
                  {tailoredResume.change_summary && (
                    <div className="banner banner-info" style={{ marginBottom: 0 }}>
                      <Sparkles size={14} />
                      <div className="banner-body">{tailoredResume.change_summary}</div>
                    </div>
                  )}
                  <div className="markdown-box">{tailoredResume.content_markdown}</div>
                </>
              ) : (
                <div className="card">
                  <EmptyState icon={<FileText size={20} />} title="No tailored resume yet">
                    Rewrites your resume to match this job's language, using only facts you've
                    provided.
                  </EmptyState>
                </div>
              )}
            </div>
          )}

          {detail && tab === "cover" && (
            <div className="stack">
              <div className="row row-between">
                <button
                  type="button"
                  className={`btn btn-sm ${coverLetter ? "" : "btn-primary"}`}
                  onClick={() => handleAction("cover")}
                  disabled={busy}
                >
                  {busyAction === "cover" ? (
                    <Loader2 size={13} className="spin" />
                  ) : (
                    <Sparkles size={13} />
                  )}
                  {busyAction === "cover"
                    ? "Writing…"
                    : coverLetter
                      ? "Regenerate"
                      : "Write cover letter"}
                </button>
                {coverLetter && (
                  <div className="row" style={{ gap: 4 }}>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={() => copyText(coverLetter.content_markdown)}
                    >
                      <Copy size={13} />
                      Copy
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm btn-ghost"
                      onClick={() =>
                        downloadText(
                          `${slug(detail.company)}-cover-letter.md`,
                          coverLetter.content_markdown
                        )
                      }
                    >
                      <Download size={13} />
                      .md
                    </button>
                  </div>
                )}
              </div>

              {coverLetter ? (
                <div className="markdown-box prose-box">{coverLetter.content_markdown}</div>
              ) : (
                <div className="card">
                  <EmptyState icon={<Mail size={20} />} title="No cover letter yet">
                    A short, factual letter based on your resume and this job.
                  </EmptyState>
                </div>
              )}
            </div>
          )}

          {detail && tab === "jd" && (
            <div className="stack">
              <div className="card">
                <div className="card-body">
                  <div className="field">
                    <label htmlFor="drawer-status">Stage</label>
                    <select
                      id="drawer-status"
                      className="select"
                      style={{ maxWidth: 220 }}
                      value={status}
                      onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
                    >
                      {STATUSES.map((st) => (
                        <option key={st} value={st}>
                          {titleCase(st)}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label htmlFor="drawer-notes">Notes</label>
                    <textarea
                      id="drawer-notes"
                      className="textarea"
                      style={{ minHeight: 80 }}
                      placeholder="Contacts, interview dates, anything to remember…"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                    />
                  </div>
                </div>
                <div className="card-footer">
                  <span className="subtle small">{trackerDirty ? "Unsaved changes" : ""}</span>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={handleSaveTracker}
                    disabled={busyAction === "tracker" || !trackerDirty}
                  >
                    {busyAction === "tracker" ? "Saving…" : "Save"}
                  </button>
                </div>
              </div>

              <div>
                <p className="section-label">Job description</p>
                <div className="markdown-box prose-box">{detail.description_text}</div>
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
    <ToastStack toasts={toasts} onDismiss={dismiss} />
    </>
  );
}
