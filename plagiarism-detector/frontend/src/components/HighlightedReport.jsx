import CopyUrlButton from "./CopyUrlButton";

export default function HighlightedReport({ sentences }) {
  if (!sentences?.length) {
    return <p className="text-sm text-slate-500">No sentence breakdown.</p>;
  }

  return (
    <div className="max-h-96 space-y-2 overflow-y-auto rounded-xl border border-slate-100 bg-slate-50/80 p-4 text-sm leading-relaxed">
      {sentences.map((s, i) => (
        <p
          key={i}
          className={`rounded-lg px-2 py-1.5 ${
            s.matched
              ? "bg-amber-100/90 text-amber-950 ring-1 ring-amber-200"
              : "text-slate-700"
          }`}
        >
          <span className="mr-2 font-mono text-xs text-slate-400">{s.index + 1}</span>
          {s.text}
          {s.matched && s.source_url && (
            <span className="ml-2 inline-flex flex-wrap items-center gap-2 align-middle">
              <a
                href={s.source_url}
                target="_blank"
                rel="noreferrer"
                className="text-xs text-brand-600 underline"
              >
                Open site
              </a>
              <CopyUrlButton url={s.source_url} label="Copy URL" />
            </span>
          )}
        </p>
      ))}
    </div>
  );
}
