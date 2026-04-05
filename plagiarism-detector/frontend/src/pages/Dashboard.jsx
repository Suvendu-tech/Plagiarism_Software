import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ShieldCheck,
  LogOut,
  FileText,
  Sparkles,
  History,
  Download,
  AlertCircle,
  Cpu,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api } from "../api/client";
import { usePlagiarismCheck } from "../hooks/usePlagiarismCheck";
import UploadZone from "../components/UploadZone";
import TextPastePanel from "../components/TextPastePanel";
import AnalysisStepper from "../components/AnalysisStepper";
import PlagiarismGauge from "../components/PlagiarismGauge";
import SourceBarChart from "../components/SourceBarChart";
import HeatmapGrid from "../components/HeatmapGrid";
import HighlightedReport from "../components/HighlightedReport";
import AiToolHints from "../components/AiToolHints";
import WebSourceLinks from "../components/WebSourceLinks";
import CopyUrlButton from "../components/CopyUrlButton";

function checkerActiveIndex(phase, hasDocument, checking, report) {
  if (!hasDocument) return -1;
  if (report) return 5;
  if (!checking) return 0;
  switch (phase) {
    case "queued":
      return 1;
    case "ai":
      return 1;
    case "web":
      return 2;
    case "internal":
      return 3;
    case "finalize":
      return 4;
    case "done":
      return 5;
    case "error":
      return 0;
    default:
      return 1;
  }
}

export default function Dashboard() {
  const { token, logout } = useAuth();
  const {
    checking,
    progress,
    progressMsg,
    phase,
    runCheck,
    setChecking,
    setPhase,
  } = usePlagiarismCheck();

  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState("");
  const [docId, setDocId] = useState(null);
  const [uploading, setUploading] = useState(false);
  /** "file" | "paste" — which input last loaded the active document */
  const [source, setSource] = useState("file");
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [err, setErr] = useState("");

  const loadHistory = useCallback(async () => {
    try {
      const { data } = await api.get("/history");
      setHistory(data.items || []);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  const hasDocument = Boolean(fileName && docId);
  const stepIndex = useMemo(
    () => checkerActiveIndex(phase, hasDocument, checking, report),
    [phase, hasDocument, checking, report]
  );

  async function handleFile(file) {
    setErr("");
    setReport(null);
    setPhase("idle");
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const res = await fetch("/upload", {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Upload failed");
      setDocId(data.document_id);
      setFileName(data.filename);
      setPreview(data.preview || "");
      setSource(data.source || "file");
    } catch (e) {
      setErr(e.message || "Upload error");
    } finally {
      setUploading(false);
    }
  }

  async function handlePasteText({ text }) {
    setErr("");
    setReport(null);
    setPhase("idle");
    setUploading(true);
    try {
      if (!token) {
        throw new Error("Not signed in — please sign in again.");
      }
      // Same auth pattern as file upload (explicit Bearer), avoids axios header timing issues.
      const res = await fetch("/upload-text", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ text }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (res.status === 401) {
          logout();
          throw new Error(
            data.error || "Session expired — please sign in again."
          );
        }
        throw new Error(data.error || "Failed to save text");
      }
      setDocId(data.document_id);
      setFileName(data.filename);
      setPreview(data.preview || "");
      setSource(data.source || "paste");
    } catch (e) {
      const msg = e.message || "Failed to save text";
      setErr(msg);
      throw new Error(msg);
    } finally {
      setUploading(false);
    }
  }

  async function onRunCheck() {
    if (!docId) return;
    setErr("");
    setReport(null);
    try {
      const result = await runCheck(docId);
      setReport(result);
      loadHistory();
    } catch (e) {
      setErr(e.response?.data?.error || e.message || "Check failed");
      setChecking(false);
    }
  }

  async function downloadPdf() {
    if (!report?.report_id) return;
    const res = await fetch(`/export-report/${report.report_id}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `plagiarism_report_${report.report_id}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const aiPct = report ? Math.round((report.ai_probability || 0) * 100) : 0;

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <header className="mb-8 flex flex-col gap-4 border-b border-slate-200/80 pb-8 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-4">
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600 to-brand-800 text-white shadow-lg shadow-brand-500/25">
            <ShieldCheck className="h-8 w-8" strokeWidth={1.75} />
          </div>
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900">
              VeriText
            </h1>
            <p className="mt-1 flex flex-wrap items-center gap-2 text-slate-600">
              <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                <Sparkles className="h-3.5 w-3.5 text-amber-500" />
                Web · Semantic · AI
              </span>
              <span className="text-sm text-slate-500">
                Enterprise-style document integrity
              </span>
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={logout}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 shadow-sm transition hover:bg-slate-50"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </header>

      <div className="mb-8">
        <AnalysisStepper
          activeIndex={stepIndex}
          checking={checking}
          progress={progress}
        />
      </div>

      {err && (
        <div className="mb-6 flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
          <span>{err}</span>
        </div>
      )}

      <div className="grid gap-8 lg:grid-cols-3">
        <section className="space-y-6 lg:col-span-1">
          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="flex items-center gap-2">
              <FileText className="h-5 w-5 text-brand-600" />
              <h2 className="text-lg font-semibold text-slate-900">Upload document</h2>
            </div>
            <p className="mt-1 text-sm text-slate-500">
              Drag & drop or browse. PDF, DOCX, and TXT are parsed server-side.
            </p>
            <div className="mt-4">
              <UploadZone onUploaded={handleFile} disabled={uploading || checking} />
            </div>
          </div>

          <TextPastePanel
            onLoaded={handlePasteText}
            disabled={uploading || checking}
          />

          {docId && fileName && (
            <div className="rounded-2xl border border-emerald-200/80 bg-gradient-to-b from-emerald-50/50 to-white p-6 shadow-sm">
              <p className="text-xs font-semibold uppercase tracking-wide text-emerald-800">
                Ready to analyze
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    source === "paste"
                      ? "bg-violet-100 text-violet-800"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {source === "paste" ? "Pasted text" : "Uploaded file"}
                </span>
                <p className="flex min-w-0 flex-1 items-center gap-2 text-sm font-medium text-slate-800">
                  <FileText className="h-4 w-4 shrink-0 text-slate-500" />
                  <span className="truncate">{fileName}</span>
                </p>
              </div>
              <p className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap text-xs leading-relaxed text-slate-600">
                {preview}
              </p>
              <button
                type="button"
                disabled={checking || !docId}
                onClick={onRunCheck}
                className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 py-3 text-sm font-semibold text-white shadow-md shadow-brand-500/20 transition hover:bg-brand-500 disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4" />
                {checking ? "Analyzing…" : "Run plagiarism check"}
              </button>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="flex items-center gap-2">
              <History className="h-5 w-5 text-slate-600" />
              <h2 className="text-lg font-semibold text-slate-900">Document history</h2>
            </div>
            <ul className="mt-3 max-h-56 space-y-2 overflow-y-auto text-sm">
              {history.map((h) => (
                <li
                  key={h.document_id}
                  className="flex justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/50 px-3 py-2"
                >
                  <span className="truncate text-slate-700">{h.filename}</span>
                  {h.plagiarism_percent != null && (
                    <span className="shrink-0 tabular-nums text-slate-600">
                      {h.plagiarism_percent}%
                    </span>
                  )}
                </li>
              ))}
              {!history.length && (
                <li className="text-slate-400">No uploads yet</li>
              )}
            </ul>
          </div>
        </section>

        <section className="space-y-6 lg:col-span-2">
          {checking && (
            <div className="rounded-2xl border border-brand-200 bg-gradient-to-r from-brand-50/90 to-white p-6 shadow-sm">
              <div className="mb-2 flex justify-between text-sm font-medium text-brand-900">
                <span className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 animate-pulse text-brand-600" />
                  Analysis in progress
                </span>
                <span className="tabular-nums">{progress}%</span>
              </div>
              <div className="h-2.5 overflow-hidden rounded-full bg-brand-100">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-brand-500 to-brand-600 transition-all duration-500"
                  style={{ width: `${progress}%` }}
                />
              </div>
              <p className="mt-2 text-xs text-brand-900/80">{progressMsg}</p>
            </div>
          )}

          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
              <h2 className="mb-2 text-center text-xs font-semibold uppercase tracking-wider text-slate-500">
                Similarity &amp; overlap
              </h2>
              {report ? (
                <>
                  <PlagiarismGauge percent={report.plagiarism_percent} />
                  <p className="mt-3 text-center text-[11px] leading-relaxed text-slate-500">
                    Combines sampled sentence matches to the open web and boosts from
                    overlap with other documents you uploaded in this workspace.
                  </p>
                </>
              ) : (
                <div className="flex h-52 flex-col items-center justify-center gap-2 text-sm text-slate-400">
                  <ShieldCheck className="h-10 w-10 opacity-40" />
                  Run a check to see scores
                </div>
              )}
            </div>
            <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
              <h2 className="mb-2 text-center text-xs font-semibold uppercase tracking-wider text-slate-500">
                AI-generated likelihood
              </h2>
              {report ? (
                <>
                  <div className="flex h-36 flex-col items-center justify-center">
                    <p className="text-4xl font-bold tabular-nums text-slate-900">
                      {aiPct}%
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      Classifier + statistical heuristics (not a court-grade test)
                    </p>
                    {report.ai_method && (
                      <p className="mt-1 font-mono text-[10px] text-slate-400">
                        Method: {report.ai_method}
                      </p>
                    )}
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-violet-500 transition-all"
                      style={{ width: `${aiPct}%` }}
                    />
                  </div>
                  <AiToolHints
                    hints={report.ai_assistant_hints}
                    aiProbability={report.ai_probability}
                  />
                </>
              ) : (
                <div className="flex h-52 flex-col items-center justify-center gap-2 text-sm text-slate-400">
                  <Cpu className="h-10 w-10 opacity-40" strokeWidth={1.25} />
                  Awaiting analysis
                </div>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">Web &amp; source matches</h2>
            <p className="text-sm text-slate-500">
              Retrieval plus lexical and neural similarity. Use{" "}
              <strong className="font-medium text-slate-600">Copy link</strong> below to
              capture URLs for citations or review.
            </p>
            {report?.declared_source?.url && (
              <div className="mt-3 rounded-xl border border-violet-200 bg-violet-50/80 px-4 py-3 text-sm text-violet-950">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <p className="font-semibold text-violet-900">Declared source page</p>
                  <CopyUrlButton url={report.declared_source.url} />
                </div>
                <a
                  href={report.declared_source.url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-1 block break-all text-violet-700 underline"
                >
                  {report.declared_source.url}
                </a>
                <p className="mt-2 text-xs text-violet-900/80">
                  Match vs full page:{" "}
                  <span className="tabular-nums font-medium">
                    {Math.round((report.declared_source.document_similarity || 0) * 100)}%
                  </span>
                  {!report.declared_source.page_fetched && report.declared_source.note && (
                    <span className="mt-1 block text-amber-800">
                      {report.declared_source.note}
                    </span>
                  )}
                </p>
              </div>
            )}
            <div className="mt-4">
              {report ? (
                <SourceBarChart sources={report.web_sources} />
              ) : (
                <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-slate-200 text-sm text-slate-400">
                  No data yet
                </div>
              )}
            </div>
            {report && (
              <WebSourceLinks
                sources={report.web_sources}
                declaredSource={report.declared_source}
              />
            )}
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-900">Plagiarism heatmap</h2>
            <p className="text-sm text-slate-500">
              Per-sentence risk (sampled for performance).
            </p>
            <div className="mt-4">
              {report ? (
                <HeatmapGrid
                  heatmap={report.heatmap}
                  sentences={report.sentences}
                />
              ) : (
                <p className="text-sm text-slate-400">—</p>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <h2 className="text-lg font-semibold text-slate-900">
                Highlighted report
              </h2>
              {report && (
                <button
                  type="button"
                  onClick={downloadPdf}
                  className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-medium text-white shadow-md transition hover:bg-slate-800"
                >
                  <Download className="h-4 w-4" />
                  Download PDF
                </button>
              )}
            </div>
            <p className="mt-1 text-sm text-slate-500">
              Flagged lines link to the closest matching URL when available. Internal
              matches:{" "}
              {report?.internal_hits?.length
                ? report.internal_hits
                    .map((x) => `${x.filename} (${(x.similarity * 100).toFixed(0)}%)`)
                    .join(", ")
                : "none"}
            </p>
            <div className="mt-4">
              {report ? (
                <HighlightedReport sentences={report.sentences} />
              ) : (
                <p className="text-sm text-slate-400">No report yet</p>
              )}
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
