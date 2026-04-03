/** Sentence-level plagiarism heatmap: color by combined similarity. */
export default function HeatmapGrid({ heatmap, sentences }) {
  const h = heatmap || [];
  if (!h.length) {
    return (
      <p className="text-sm text-slate-500">No sentence samples in this run.</p>
    );
  }

  return (
    <div className="flex flex-wrap gap-1">
      {h.map((score, i) => {
        const s = Math.min(1, Math.max(0, score));
        const bg =
          s > 0.65
            ? "bg-red-500"
            : s > 0.45
              ? "bg-amber-400"
              : s > 0.25
                ? "bg-yellow-200"
                : "bg-emerald-200";
        const title = sentences?.[i]?.text || `Sentence ${i + 1}`;
        return (
          <div
            key={i}
            title={title}
            className={`h-3 w-3 rounded-sm ${bg} ring-1 ring-white/50`}
          />
        );
      })}
    </div>
  );
}
