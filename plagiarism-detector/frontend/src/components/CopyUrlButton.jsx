import { useState } from "react";
import { Check, Copy } from "lucide-react";

export default function CopyUrlButton({ url, label = "Copy link", className = "" }) {
  const [done, setDone] = useState(false);

  if (!url) return null;

  async function onCopy() {
    try {
      await navigator.clipboard.writeText(url);
      setDone(true);
      setTimeout(() => setDone(false), 2000);
    } catch {
      setDone(false);
    }
  }

  return (
    <button
      type="button"
      onClick={onCopy}
      title="Copy URL to clipboard"
      className={`inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 ${className}`}
    >
      {done ? (
        <>
          <Check className="h-3.5 w-3.5 text-emerald-600" />
          Copied
        </>
      ) : (
        <>
          <Copy className="h-3.5 w-3.5 text-slate-500" />
          {label}
        </>
      )}
    </button>
  );
}
