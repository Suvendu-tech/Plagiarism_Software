import { useMemo, useState } from "react";
import { Link2, ListChecks } from "lucide-react";
import CopyUrlButton from "./CopyUrlButton";

/**
 * Clickable source URLs with per-link copy and "copy all" (for reports / citations).
 */
export default function WebSourceLinks({ sources, declaredSource }) {
  const [allCopied, setAllCopied] = useState(false);

  const rows = useMemo(() => {
    const out = [];
    if (declaredSource?.url) {
      out.push({
        key: `declared-${declaredSource.url}`,
        url: declaredSource.url,
        title: declaredSource.title || "Declared source page",
        badge: "Declared",
      });
    }
    (sources || []).forEach((s, i) => {
      const u = s.url;
      if (!u) return;
      if (out.some((r) => r.url === u)) return;
      out.push({
        key: `src-${i}-${u}`,
        url: u,
        title: s.title || s.url || `Source ${i + 1}`,
        badge: null,
      });
    });
    return out;
  }, [sources, declaredSource]);

  async function copyAll() {
    const text = rows.map((r) => r.url).join("\n");
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      setAllCopied(true);
      setTimeout(() => setAllCopied(false), 2000);
    } catch {
      setAllCopied(false);
    }
  }

  if (!rows.length) {
    return null;
  }

  return (
    <div className="mt-4 rounded-xl border border-slate-200/90 bg-slate-50/60 p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-600">
          <Link2 className="h-4 w-4 text-brand-600" />
          Website links
        </h3>
        <button
          type="button"
          onClick={copyAll}
          className="inline-flex items-center gap-1.5 rounded-lg border border-brand-200 bg-white px-3 py-1.5 text-xs font-medium text-brand-800 shadow-sm transition hover:bg-brand-50"
        >
          <ListChecks className="h-3.5 w-3.5" />
          {allCopied ? "All copied" : "Copy all URLs"}
        </button>
      </div>
      <ul className="space-y-2">
        {rows.map((r) => (
          <li
            key={r.key}
            className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-white bg-white/90 px-3 py-2 shadow-sm"
          >
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="line-clamp-1 text-sm font-medium text-slate-800">
                  {r.title}
                </span>
                {r.badge && (
                  <span className="rounded-md bg-violet-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-violet-800">
                    {r.badge}
                  </span>
                )}
              </div>
              <a
                href={r.url}
                target="_blank"
                rel="noreferrer"
                className="mt-0.5 block break-all text-xs text-brand-600 underline decoration-brand-300 underline-offset-2 hover:text-brand-700"
              >
                {r.url}
              </a>
            </div>
            <CopyUrlButton url={r.url} className="self-start" />
          </li>
        ))}
      </ul>
    </div>
  );
}
