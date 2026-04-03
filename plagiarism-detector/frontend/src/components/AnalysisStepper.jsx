import {
  FileUp,
  Cpu,
  Globe2,
  Database,
  FileCheck,
  CheckCircle2,
} from "lucide-react";

const STEPS = [
  { id: "document", label: "Document", icon: FileUp, desc: "Text extracted" },
  { id: "ai", label: "AI scan", icon: Cpu, desc: "Generated-text model" },
  { id: "web", label: "Web match", icon: Globe2, desc: "TF-IDF & semantics" },
  { id: "internal", label: "Corpus", icon: Database, desc: "Internal overlap" },
  { id: "report", label: "Report", icon: FileCheck, desc: "Scores & export" },
];

/**
 * @param {number} activeIndex -1 = no doc yet; 0–4 = current pipeline stage; 5 = finished
 */
export default function AnalysisStepper({ activeIndex, checking, progress }) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-gradient-to-b from-white to-slate-50/80 p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">Checker pipeline</h3>
        {checking && (
          <span className="rounded-full bg-brand-100 px-2.5 py-0.5 text-xs font-medium text-brand-800">
            {progress}%
          </span>
        )}
      </div>
      <ol className="grid gap-3 sm:grid-cols-5">
        {STEPS.map((step, i) => {
          const Icon = step.icon;
          const done =
            activeIndex === 5 ||
            activeIndex > i ||
            (activeIndex === 0 && i === 0);
          const current = checking && activeIndex === i;

          return (
            <li
              key={step.id}
              className={`flex flex-col items-center text-center ${
                activeIndex < 0 ? "opacity-40" : done || current ? "opacity-100" : "opacity-45"
              }`}
            >
              <div
                className={`mb-2 flex h-11 w-11 items-center justify-center rounded-xl border-2 transition ${
                  current
                    ? "border-brand-500 bg-brand-50 text-brand-700 shadow-md ring-2 ring-brand-200"
                    : done
                      ? "border-emerald-400 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-white text-slate-400"
                }`}
              >
                <Icon className="h-5 w-5 shrink-0" strokeWidth={2} />
              </div>
              <span className="text-xs font-semibold text-slate-800">{step.label}</span>
              <span className="mt-0.5 hidden text-[10px] text-slate-500 sm:block">
                {step.desc}
              </span>
            </li>
          );
        })}
      </ol>
      {activeIndex === 5 && (
        <div className="mt-4 flex items-center justify-center gap-2 rounded-lg bg-emerald-50 py-2 text-sm font-medium text-emerald-800">
          <CheckCircle2 className="h-4 w-4" />
          Report ready
        </div>
      )}
    </div>
  );
}
