import { useState } from "react";
import { AlignLeft, Loader2 } from "lucide-react";

const MIN_CHARS = 40;

/**
 * Paste raw text for plagiarism comparison (same API pipeline as file upload).
 */
export default function TextPastePanel({ onLoaded, disabled }) {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [loading, setLoading] = useState(false);
  const [localErr, setLocalErr] = useState("");

  const count = body.length;
  const ok = count >= MIN_CHARS;

  async function submit() {
    setLocalErr("");
    if (!ok) {
      setLocalErr(`Enter at least ${MIN_CHARS} characters.`);
      return;
    }
    setLoading(true);
    try {
      await onLoaded?.({ text: body, title: title.trim() || undefined });
    } catch (e) {
      setLocalErr(e.message || "Could not load text");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
      <div className="flex items-center gap-2">
        <AlignLeft className="h-5 w-5 text-violet-600" />
        <h2 className="text-lg font-semibold text-slate-900">Paste text</h2>
      </div>
      <p className="mt-1 text-sm text-slate-500">
        Compare pasted content against the web, corpus, and AI detectors — no file
        required.
      </p>
      <label className="mt-4 block text-xs font-medium uppercase tracking-wide text-slate-500">
        Label (optional)
      </label>
      <input
        type="text"
        placeholder="e.g. Essay draft"
        className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 outline-none ring-violet-500 focus:ring-2"
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        disabled={disabled || loading}
      />
      <label className="mt-3 block text-xs font-medium uppercase tracking-wide text-slate-500">
        Text to analyze
      </label>
      <textarea
        className="mt-1 min-h-[140px] w-full resize-y rounded-lg border border-slate-200 px-3 py-2.5 font-mono text-sm leading-relaxed text-slate-800 outline-none ring-violet-500 focus:ring-2"
        placeholder="Paste paragraphs here (minimum 40 characters)…"
        value={body}
        onChange={(e) => setBody(e.target.value)}
        disabled={disabled || loading}
        spellCheck
      />
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span>
          {count} / 500,000 characters
          {!ok && <span className="text-amber-600"> — need {MIN_CHARS - count} more</span>}
        </span>
      </div>
      {localErr && (
        <p className="mt-2 text-sm text-red-600">{localErr}</p>
      )}
      <button
        type="button"
        onClick={submit}
        disabled={disabled || loading || !ok}
        className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl border-2 border-violet-500 bg-violet-50 py-3 text-sm font-semibold text-violet-900 transition hover:bg-violet-100 disabled:opacity-50"
      >
        {loading ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading…
          </>
        ) : (
          <>
            <AlignLeft className="h-4 w-4" />
            Use pasted text for comparison
          </>
        )}
      </button>
    </div>
  );
}
