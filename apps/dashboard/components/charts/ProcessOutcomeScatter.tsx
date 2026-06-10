"use client";

import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AGENT_IDS, agentColor, agentName } from "@/lib/colors";

export interface ScatterPoint {
  critic_composite: number;
  brier_contribution: number;
  ticker: string;
  as_of: string;
  agent_id: string;
}

export default function ProcessOutcomeScatter({ points }: { points: ScatterPoint[] }) {
  if (points.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-ink-400">
        No resolved, critic-scored predictions yet for this experiment.
      </div>
    );
  }

  const byAgent = new Map<string, ScatterPoint[]>();
  for (const p of points) {
    const list = byAgent.get(p.agent_id) ?? [];
    list.push(p);
    byAgent.set(p.agent_id, list);
  }

  return (
    <div className="h-[380px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
          <CartesianGrid stroke="#222938" strokeDasharray="3 3" />
          <XAxis
            type="number"
            dataKey="critic_composite"
            name="critic composite"
            domain={[0, 5]}
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            label={{
              value: "critic composite (process quality, 0–5)",
              position: "insideBottom",
              offset: -14,
              style: { fill: "#8b96ad", fontSize: 11 },
            }}
          />
          <YAxis
            type="number"
            dataKey="brier_contribution"
            name="Brier contribution"
            domain={[0, 1]}
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            label={{
              value: "Brier contribution (lower is better)",
              angle: -90,
              position: "insideLeft",
              style: { fill: "#8b96ad", fontSize: 11, textAnchor: "middle" },
            }}
          />
          <Tooltip
            cursor={{ strokeDasharray: "3 3" }}
            contentStyle={{
              backgroundColor: "#12161f",
              border: "1px solid #323b4f",
              borderRadius: 8,
              fontSize: 12,
            }}
            formatter={(value: number, name: string) => [Number(value).toFixed(3), name]}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {AGENT_IDS.filter((id) => byAgent.has(id)).map((id) => (
            <Scatter
              key={id}
              name={agentName(id)}
              data={byAgent.get(id)}
              fill={agentColor(id)}
              fillOpacity={0.55}
              isAnimationActive={false}
              shape="circle"
            />
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}
