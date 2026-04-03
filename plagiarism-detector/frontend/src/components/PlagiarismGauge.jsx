/** Circular gauge for overall plagiarism percentage (SVG, no chart deps). */
export default function PlagiarismGauge({ percent }) {
  const p = Math.min(100, Math.max(0, Number(percent) || 0));
  const color = p > 60 ? "#ef4444" : p > 35 ? "#f59e0b" : "#22c55e";
  const c = 2 * Math.PI * 42;
  const dash = (p / 100) * c;

  return (
    <div className="flex flex-col items-center justify-center py-4">
      <div className="relative h-44 w-44">
        <svg className="h-full w-full -rotate-90" viewBox="0 0 100 100" aria-hidden>
          <circle
            cx="50"
            cy="50"
            r="42"
            stroke="#e2e8f0"
            strokeWidth="10"
            fill="none"
          />
          <circle
            cx="50"
            cy="50"
            r="42"
            stroke={color}
            strokeWidth="10"
            fill="none"
            strokeDasharray={`${dash} ${c}`}
            strokeLinecap="round"
            className="transition-all duration-700"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-3xl font-bold tabular-nums text-slate-900">
            {p.toFixed(1)}%
          </span>
        </div>
      </div>
      <p className="mt-2 text-xs font-medium uppercase tracking-wide text-slate-500">
        Plagiarism score
      </p>
    </div>
  );
}
