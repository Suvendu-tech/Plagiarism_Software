import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  View,
  Text,
  TextInput,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  ActivityIndicator,
  Alert,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import * as DocumentPicker from "expo-document-picker";
import * as FileSystem from "expo-file-system";
import * as Sharing from "expo-sharing";
import { Ionicons } from "@expo/vector-icons";
import { createClient } from "../api";
import { getApiBase } from "../config";
import { useAuth } from "../context/AuthContext";

export default function HomeScreen({ navigation }) {
  const { token, logout } = useAuth();
  const api = useMemo(() => createClient(token), [token]);

  const [fileName, setFileName] = useState("");
  const [preview, setPreview] = useState("");
  const [docId, setDocId] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [checking, setChecking] = useState(false);
  const [progress, setProgress] = useState(0);
  const [progressMsg, setProgressMsg] = useState("");
  const [report, setReport] = useState(null);
  const [history, setHistory] = useState([]);
  const [busyPdf, setBusyPdf] = useState(false);
  const [pasteTitle, setPasteTitle] = useState("");
  const [pasteBody, setPasteBody] = useState("");

  const loadHistory = useCallback(async () => {
    try {
      const { data } = await api.get("/history");
      setHistory(data.items || []);
    } catch {
      /* ignore */
    }
  }, [api]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  async function pickAndUpload() {
    setReport(null);
    const res = await DocumentPicker.getDocumentAsync({
      copyToCacheDirectory: true,
      type: ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain"],
    });
    if (res.canceled || !res.assets?.[0]) return;
    const asset = res.assets[0];
    const name = asset.name || "document";
    const lower = name.toLowerCase();
    if (![".pdf", ".docx", ".txt"].some((e) => lower.endsWith(e))) {
      Alert.alert("Unsupported file", "Use PDF, DOCX, or TXT.");
      return;
    }
    setUploading(true);
    try {
      const form = new FormData();
      form.append("file", {
        uri: asset.uri,
        name,
        type: asset.mimeType || "application/octet-stream",
      });
      const base = getApiBase();
      const up = await fetch(`${base}/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: form,
      });
      const data = await up.json();
      if (!up.ok) throw new Error(data.error || "Upload failed");
      setDocId(data.document_id);
      setFileName(data.filename || name);
      setPreview((data.preview || "").slice(0, 1200));
      loadHistory();
    } catch (e) {
      Alert.alert("Upload error", e.message || "Failed");
    } finally {
      setUploading(false);
    }
  }

  async function submitPaste() {
    const t = pasteBody.trim();
    if (t.length < 40) {
      Alert.alert("Paste text", "Enter at least 40 characters.");
      return;
    }
    setReport(null);
    setUploading(true);
    try {
      const { data } = await api.post("/upload-text", {
        text: pasteBody,
        title: pasteTitle.trim() || undefined,
      });
      setDocId(data.document_id);
      setFileName(data.filename || "Pasted text.txt");
      setPreview((data.preview || "").slice(0, 1200));
      loadHistory();
    } catch (e) {
      Alert.alert("Paste error", e.response?.data?.error || e.message || "Failed");
    } finally {
      setUploading(false);
    }
  }

  async function runCheck() {
    if (!docId) return;
    setChecking(true);
    setProgress(0);
    setProgressMsg("");
    setReport(null);
    try {
      const { data } = await api.post("/check-plagiarism", { document_id: docId });
      const poll = async () => {
        const max = 120;
        let delay = 800;
        for (let i = 0; i < max; i++) {
          const { data: job } = await api.get(`/job/${data.job_id}`);
          setProgress(Math.round((job.progress || 0) * 100));
          setProgressMsg(job.message || "");
          if (job.status === "done" && job.report_id) {
            const rep = await api.get(`/report/${job.report_id}`);
            setReport(rep.data);
            loadHistory();
            return;
          }
          if (job.status === "error") throw new Error(job.error || "Failed");
          await new Promise((r) => setTimeout(r, delay));
          delay = Math.min(2200, delay + 40);
        }
        throw new Error("Timed out");
      };
      await poll();
    } catch (e) {
      Alert.alert("Analysis", e.message || "Check failed");
    } finally {
      setChecking(false);
      setProgress(0);
      setProgressMsg("");
    }
  }

  async function sharePdf() {
    if (!report?.report_id) return;
    setBusyPdf(true);
    try {
      const base = getApiBase();
      const path = FileSystem.cacheDirectory + `report_${report.report_id}.pdf`;
      const dl = await FileSystem.downloadAsync(`${base}/export-report/${report.report_id}`, path, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (await Sharing.isAvailableAsync()) {
        await Sharing.shareAsync(dl.uri, { mimeType: "application/pdf", dialogTitle: "Plagiarism report" });
      } else {
        Alert.alert("Saved", dl.uri);
      }
    } catch (e) {
      Alert.alert("PDF", e.message || "Could not export");
    } finally {
      setBusyPdf(false);
    }
  }

  async function onLogout() {
    await logout();
  }

  const aiPct = report ? Math.round((report.ai_probability || 0) * 100) : 0;
  const plPct = report ? Number(report.plagiarism_percent || 0).toFixed(1) : "—";

  return (
    <SafeAreaView style={styles.safe}>
      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.header}>
          <View style={styles.brandRow}>
            <View style={styles.brandIcon}>
              <Ionicons name="shield-checkmark" size={28} color="#fff" />
            </View>
            <View>
              <Text style={styles.brandTitle}>VeriText</Text>
              <Text style={styles.brandSub}>Mobile checker</Text>
            </View>
          </View>
          <TouchableOpacity style={styles.outBtn} onPress={onLogout}>
            <Ionicons name="log-out-outline" size={22} color="#334155" />
          </TouchableOpacity>
        </View>

        <View style={styles.card}>
          <View style={styles.cardHead}>
            <Ionicons name="cloud-upload-outline" size={22} color="#0284c7" />
            <Text style={styles.cardTitle}> Document</Text>
          </View>
          <Text style={styles.cardDesc}>Pick a PDF, DOCX, or TXT file to analyze.</Text>
          <TouchableOpacity style={styles.primaryBtn} onPress={pickAndUpload} disabled={uploading || checking}>
            {uploading ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <>
                <Ionicons name="folder-open-outline" size={22} color="#fff" />
                <Text style={styles.primaryBtnText}> Choose file</Text>
              </>
            )}
          </TouchableOpacity>
        </View>

        <View style={styles.card}>
          <View style={styles.cardHead}>
            <Ionicons name="reader-outline" size={22} color="#7c3aed" />
            <Text style={styles.cardTitle}> Paste text</Text>
          </View>
          <Text style={styles.cardDesc}>Or paste content for the same analysis (min 40 characters).</Text>
          <TextInput
            style={styles.pasteTitle}
            placeholder="Label (optional)"
            value={pasteTitle}
            onChangeText={setPasteTitle}
            editable={!uploading && !checking}
          />
          <TextInput
            style={styles.pasteArea}
            placeholder="Paste paragraphs here…"
            value={pasteBody}
            onChangeText={setPasteBody}
            multiline
            textAlignVertical="top"
            editable={!uploading && !checking}
          />
          <Text style={styles.pasteCount}>{pasteBody.length} characters</Text>
          <TouchableOpacity style={styles.pasteBtn} onPress={submitPaste} disabled={uploading || checking}>
            {uploading ? (
              <ActivityIndicator color="#5b21b6" />
            ) : (
              <>
                <Ionicons name="text-outline" size={20} color="#5b21b6" />
                <Text style={styles.pasteBtnText}> Use pasted text</Text>
              </>
            )}
          </TouchableOpacity>
        </View>

        {!!fileName && !!docId && (
          <View style={styles.previewBox}>
            <View style={styles.previewHead}>
              <Ionicons name="document-text-outline" size={18} color="#64748b" />
              <Text style={styles.previewName} numberOfLines={1}>
                {fileName}
              </Text>
            </View>
            <Text style={styles.previewText} numberOfLines={8}>
              {preview}
            </Text>
            <TouchableOpacity style={styles.secondaryBtn} onPress={runCheck} disabled={checking || !docId}>
              {checking ? (
                <ActivityIndicator color="#0284c7" />
              ) : (
                <>
                  <Ionicons name="analytics-outline" size={20} color="#0284c7" />
                  <Text style={styles.secondaryBtnText}> Run plagiarism check</Text>
                </>
              )}
            </TouchableOpacity>
          </View>
        )}

        {checking && (
          <View style={styles.progressCard}>
            <View style={styles.progressTop}>
              <Ionicons name="pulse" size={20} color="#0369a1" />
              <Text style={styles.progressTitle}> {progress}%</Text>
            </View>
            <View style={styles.barBg}>
              <View style={[styles.barFill, { width: `${progress}%` }]} />
            </View>
            <Text style={styles.progressMsg}>{progressMsg}</Text>
          </View>
        )}

        {!!report && (
          <View style={styles.card}>
            <View style={styles.rowMetrics}>
              <View style={styles.metric}>
                <Ionicons name="pie-chart-outline" size={20} color="#0284c7" />
                <Text style={styles.metricLabel}>Plagiarism</Text>
                <Text style={styles.metricVal}>{plPct}%</Text>
              </View>
              <View style={styles.metric}>
                <Ionicons name="hardware-chip-outline" size={20} color="#7c3aed" />
                <Text style={styles.metricLabel}>AI score</Text>
                <Text style={styles.metricVal}>{aiPct}%</Text>
              </View>
            </View>
            <TouchableOpacity style={styles.pdfBtn} onPress={sharePdf} disabled={busyPdf}>
              {busyPdf ? (
                <ActivityIndicator color="#fff" />
              ) : (
                <>
                  <Ionicons name="download-outline" size={22} color="#fff" />
                  <Text style={styles.pdfBtnText}> Export PDF</Text>
                </>
              )}
            </TouchableOpacity>
          </View>
        )}

        <View style={styles.card}>
          <View style={styles.cardHead}>
            <Ionicons name="time-outline" size={22} color="#334155" />
            <Text style={styles.cardTitle}> Recent</Text>
          </View>
          {history.slice(0, 8).map((h) => (
            <View key={h.document_id} style={styles.histRow}>
              <Ionicons name="document-outline" size={18} color="#94a3b8" />
              <Text style={styles.histName} numberOfLines={1}>
                {h.filename}
              </Text>
              {h.plagiarism_percent != null && (
                <Text style={styles.histPct}>{h.plagiarism_percent}%</Text>
              )}
            </View>
          ))}
          {!history.length && <Text style={styles.muted}>No uploads yet.</Text>}
        </View>
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: "#f1f5f9" },
  scroll: { padding: 16, paddingBottom: 40 },
  header: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginBottom: 16 },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 12 },
  brandIcon: {
    width: 52,
    height: 52,
    borderRadius: 16,
    backgroundColor: "#0284c7",
    alignItems: "center",
    justifyContent: "center",
  },
  brandTitle: { fontSize: 22, fontWeight: "800", color: "#0f172a" },
  brandSub: { fontSize: 13, color: "#64748b" },
  outBtn: {
    padding: 10,
    borderRadius: 12,
    backgroundColor: "#fff",
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  card: {
    backgroundColor: "#fff",
    borderRadius: 16,
    padding: 16,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  cardHead: { flexDirection: "row", alignItems: "center", marginBottom: 6 },
  cardTitle: { fontSize: 17, fontWeight: "700", color: "#0f172a" },
  cardDesc: { fontSize: 13, color: "#64748b", marginBottom: 12 },
  pasteTitle: {
    borderWidth: 1,
    borderColor: "#e2e8f0",
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    marginBottom: 8,
    fontSize: 15,
    color: "#0f172a",
  },
  pasteArea: {
    minHeight: 120,
    borderWidth: 1,
    borderColor: "#e2e8f0",
    borderRadius: 10,
    padding: 12,
    fontSize: 14,
    color: "#0f172a",
    marginBottom: 6,
  },
  pasteCount: { fontSize: 12, color: "#64748b", marginBottom: 10 },
  pasteBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 2,
    borderColor: "#7c3aed",
    backgroundColor: "#f5f3ff",
    paddingVertical: 12,
    borderRadius: 12,
    gap: 6,
  },
  pasteBtnText: { color: "#5b21b6", fontWeight: "700", fontSize: 15 },
  primaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#0284c7",
    paddingVertical: 14,
    borderRadius: 14,
    gap: 8,
  },
  primaryBtnText: { color: "#fff", fontWeight: "700", fontSize: 16 },
  previewBox: {
    marginBottom: 14,
    padding: 12,
    borderRadius: 12,
    backgroundColor: "#f8fafc",
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  previewHead: { flexDirection: "row", alignItems: "center", gap: 8, marginBottom: 8 },
  previewName: { flex: 1, fontWeight: "600", color: "#0f172a" },
  previewText: { fontSize: 12, color: "#475569", lineHeight: 18 },
  secondaryBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    marginTop: 12,
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 2,
    borderColor: "#0284c7",
    gap: 6,
  },
  secondaryBtnText: { color: "#0284c7", fontWeight: "700", fontSize: 15 },
  progressCard: {
    backgroundColor: "#e0f2fe",
    borderRadius: 16,
    padding: 16,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: "#7dd3fc",
  },
  progressTop: { flexDirection: "row", alignItems: "center", marginBottom: 8 },
  progressTitle: { fontWeight: "800", color: "#0369a1", fontSize: 16 },
  barBg: { height: 8, borderRadius: 4, backgroundColor: "#bae6fd", overflow: "hidden" },
  barFill: { height: 8, backgroundColor: "#0284c7", borderRadius: 4 },
  progressMsg: { marginTop: 8, fontSize: 12, color: "#075985" },
  rowMetrics: { flexDirection: "row", gap: 12, marginBottom: 14 },
  metric: {
    flex: 1,
    backgroundColor: "#f8fafc",
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: "#e2e8f0",
  },
  metricLabel: { fontSize: 11, color: "#64748b", marginTop: 4, textTransform: "uppercase" },
  metricVal: { fontSize: 22, fontWeight: "800", color: "#0f172a", marginTop: 4 },
  pdfBtn: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "#0f172a",
    paddingVertical: 14,
    borderRadius: 14,
    gap: 8,
  },
  pdfBtnText: { color: "#fff", fontWeight: "700", fontSize: 16 },
  histRow: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    paddingVertical: 10,
    borderBottomWidth: StyleSheet.hairlineWidth,
    borderBottomColor: "#e2e8f0",
  },
  histName: { flex: 1, fontSize: 14, color: "#334155" },
  histPct: { fontVariant: ["tabular-nums"], color: "#64748b" },
  muted: { color: "#94a3b8", fontSize: 14 },
});
