import { useCallback, useState } from "react";
import { UploadCloud, FileType2 } from "lucide-react";

export default function UploadZone({ onUploaded, disabled }) {
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState("");

  const handleFiles = useCallback(
    async (files) => {
      setError("");
      const f = files?.[0];
      if (!f) return;
      const ok = [".pdf", ".docx", ".txt"].some((ext) =>
        f.name.toLowerCase().endsWith(ext)
      );
      if (!ok) {
        setError("Use PDF, DOCX, or TXT");
        return;
      }
      onUploaded?.(f);
    },
    [onUploaded]
  );

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        handleFiles(e.dataTransfer.files);
      }}
      className={`relative rounded-2xl border-2 border-dashed px-6 py-12 text-center transition ${
        drag
          ? "border-brand-500 bg-brand-50"
          : "border-slate-200 bg-white hover:border-brand-300"
      } ${disabled ? "pointer-events-none opacity-60" : ""}`}
    >
      <input
        type="file"
        accept=".pdf,.docx,.txt"
        className="absolute inset-0 cursor-pointer opacity-0"
        disabled={disabled}
        onChange={(e) => handleFiles(e.target.files)}
      />
      <div className="pointer-events-none">
        <div
          className={`mx-auto mb-4 flex h-16 w-16 items-center justify-center rounded-2xl ${
            drag ? "bg-brand-200 text-brand-800" : "bg-brand-100 text-brand-700"
          }`}
        >
          <UploadCloud className="h-8 w-8" strokeWidth={1.75} />
        </div>
        <p className="flex items-center justify-center gap-2 font-medium text-slate-800">
          <FileType2 className="h-4 w-4 text-slate-500" />
          Drop a document here
        </p>
        <p className="mt-1 text-sm text-slate-500">or click to browse — PDF, DOCX, TXT</p>
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
    </div>
  );
}
