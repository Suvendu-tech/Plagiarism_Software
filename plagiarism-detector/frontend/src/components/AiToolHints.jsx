import { Bot } from "lucide-react";

const STYLES = {
  openai_chatgpt: "border-emerald-200/80 bg-emerald-50/90 text-emerald-950",
  google_gemini: "border-blue-200/80 bg-blue-50/90 text-blue-950",
  anthropic_claude: "border-amber-200/80 bg-amber-50/90 text-amber-950",
  generic_llm: "border-slate-200/80 bg-slate-100/90 text-slate-800",
};

/** Fallback copy when API shape is missing fields (avoids empty / “unknown” UI). */
const BY_ID = {
  openai_chatgpt: {
    tools: "ChatGPT · OpenAI",
    label: "Style match",
  },
  google_gemini: {
    tools: "Google Gemini",
    label: "Style match",
  },
  anthropic_claude: {
    tools: "Claude · Anthropic",
    label: "Style match",
  },
  generic_llm: {
    tools: "AI assistants",
    label: "Generic wording",
  },
};

function normalizeHint(raw, index) {
  const id =
    typeof raw?.id === "string" && STYLES[raw.id] ? raw.id : "generic_llm";
  const fallback = BY_ID[id];

  let toolsLine = "";
  if (Array.isArray(raw?.tools)) {
    toolsLine = raw.tools
      .map((x) => (x == null ? "" : String(x).trim()))
      .filter(Boolean)
      .join(" · ");
  }
  if (!toolsLine) toolsLine = fallback.tools;

  let labelLine =
    typeof raw?.label === "string" && raw.label.trim() ? raw.label.trim() : "";
  if (!labelLine) labelLine = fallback.label;

  return {
    key: `${id}-${index}`,
    id,
    toolsLine,
    labelLine,
  };
}

/**
 * Indicative phrasing hints (ChatGPT / Gemini / Claude–style). Not attribution.
 */
export default function AiToolHints({ hints, aiProbability }) {
  const pct = Math.round((aiProbability || 0) * 100);
  const list = Array.isArray(hints) ? hints : [];
  const normalized = list.map(normalizeHint);

  return (
    <div className="mt-2 rounded-lg border border-violet-100/80 bg-violet-50/35 px-2 py-1.5">
      <div className="flex items-center gap-1.5">
        <Bot className="h-3.5 w-3.5 shrink-0 text-violet-600" aria-hidden />
        <span className="text-[11px] font-semibold text-slate-800">
          AI phrasing hints
        </span>
      </div>
      <p className="mt-0.5 text-[10px] leading-snug text-slate-500">
        Heuristic only — not proof of ChatGPT, Gemini, or Claude.
      </p>
      {normalized.length > 0 ? (
        <ul className="mt-1 flex flex-wrap gap-1">
          {normalized.map((h) => (
            <li key={h.key}>
              <span
                className={`inline-flex max-w-full items-baseline gap-1 rounded border px-1.5 py-0.5 text-[10px] leading-tight shadow-sm ${STYLES[h.id]}`}
              >
                <span className="font-semibold">{h.toolsLine}</span>
                <span className="text-[9px] opacity-80">({h.labelLine})</span>
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-[10px] text-slate-500">
          No specific phrases · model score {pct}%
        </p>
      )}
    </div>
  );
}
