import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";

export default function SourceBarChart({ sources }) {
  const data = (sources || []).slice(0, 8).map((s, i) => ({
    name: (s.title || s.url || `Source ${i + 1}`).slice(0, 28),
    sim: Math.round((s.similarity || 0) * 100),
    url: s.url,
  }));

  if (!data.length) {
    return (
      <div className="flex h-48 items-center justify-center rounded-xl border border-dashed border-slate-200 text-sm text-slate-500">
        No web source matches above threshold
      </div>
    );
  }

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer>
        <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
          <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} />
          <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11 }} />
          <Tooltip
            formatter={(v) => [`${v}%`, "Similarity"]}
            labelFormatter={(_, p) => p?.[0]?.payload?.url || ""}
          />
          <Bar dataKey="sim" radius={[0, 6, 6, 0]}>
            {data.map((_, i) => (
              <Cell key={i} fill={i % 2 ? "#0ea5e9" : "#38bdf8"} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
