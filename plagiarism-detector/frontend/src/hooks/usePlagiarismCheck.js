import { useCallback, useRef, useState } from "react";
import { api } from "../api/client";

/**
 * Polls /job/:id with adaptive interval, maps backend progress to checker phases.
 */
export function usePlagiarismCheck() {
  const [checking, setChecking] = useState(false);
  const [progress, setProgress] = useState(0);
  const [progressMsg, setProgressMsg] = useState("");
  const [phase, setPhase] = useState("idle"); // idle | queued | ai | web | internal | finalize | done | error
  const abortRef = useRef(false);

  const mapPhase = useCallback((p, msg) => {
    const m = (msg || "").toLowerCase();
    if (m.includes("phase 1")) return "ai";
    if (m.includes("phase 2")) return "web";
    if (m.includes("phase 3")) return "internal";
    if (m.includes("phase 4")) return "finalize";
    if (p < 0.12) return "ai";
    if (p < 0.78) return "web";
    if (p < 0.94) return "internal";
    return "finalize";
  }, []);

  const runCheck = useCallback(
    async (documentId) => {
      abortRef.current = false;
      setChecking(true);
      setProgress(0);
      setProgressMsg("Starting…");
      setPhase("queued");

      const { data } = await api.post("/check-plagiarism", {
        document_id: documentId,
      });
      const jobId = data.job_id;

      const maxIterations = 120;
      let interval = 800;

      for (let i = 0; i < maxIterations; i++) {
        if (abortRef.current) throw new Error("Cancelled");

        const { data: job } = await api.get(`/job/${jobId}`);
        const pct = Math.round((job.progress || 0) * 100);
        setProgress(pct);
        setProgressMsg(job.message || "");
        setPhase(mapPhase(job.progress || 0, job.message));

        if (job.status === "done" && job.report_id) {
          setPhase("done");
          const rep = await api.get(`/report/${job.report_id}`);
          setChecking(false);
          setProgress(100);
          return rep.data;
        }
        if (job.status === "error") {
          setPhase("error");
          setChecking(false);
          throw new Error(job.error || "Analysis failed");
        }

        await new Promise((r) => setTimeout(r, interval));
        interval = Math.min(2200, interval + 40);
      }

      setChecking(false);
      setPhase("error");
      throw new Error("Timed out waiting for analysis");
    },
    [mapPhase]
  );

  const cancel = useCallback(() => {
    abortRef.current = true;
  }, []);

  return {
    checking,
    progress,
    progressMsg,
    phase,
    runCheck,
    cancel,
    setChecking,
    setProgress,
    setProgressMsg,
    setPhase,
  };
}
