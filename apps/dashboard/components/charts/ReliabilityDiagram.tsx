"use client";

import {
  Bar,
  CartesianGrid,
  ComposedChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ReliabilityBin } from "@/lib/data/agents";

interface DiagramPoint {
  confidence: number;
  frequency: number;
  n: number;
  binCenter: number;
  label: string;
}

function dotRadius(n: number, maxN: number): number {
  if (maxN <= 0) return 4;
  return 4 + 8 * Math.sqrt(n / maxN);
}

export default function ReliabilityDiagram({
  bins,
  color,
}: {
  bins: ReliabilityBin[];
  color: string;
}) {
  const points: DiagramPoint[] = bins
    .filter((b) => b.n > 0 && b.confidence !== null && b.frequency !== null)
    .map((b) => ({
      confidence: b.confidence as number,
      frequency: b.frequency as number,
      n: b.n,
      // scatter x resolves through the shared XAxis dataKey ("binCenter"),
      // so the point's binCenter is its mean stated confidence.
      binCenter: b.confidence as number,
      label: `${b.lo.toFixed(2)}–${b.hi.toFixed(2)}`,
    }));

  const barData = bins.map((b) => ({
    binCenter: (b.lo + b.hi) / 2,
    n: b.n,
    label: `${b.lo.toFixed(2)}–${b.hi.toFixed(2)}`,
  }));

  const maxN = Math.max(1, ...points.map((p) => p.n));

  if (points.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-ink-400">
        No populated calibration bins yet.
      </div>
    );
  }

  return (
    <div className="h-[320px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart
          data={barData}
          margin={{ top: 8, right: 16, bottom: 20, left: 8 }}
        >
          <CartesianGrid stroke="#222938" strokeDasharray="3 3" />
          <XAxis
            dataKey="binCenter"
            type="number"
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            label={{
              value: "stated confidence",
              position: "insideBottom",
              offset: -12,
              style: { fill: "#8b96ad", fontSize: 11 },
            }}
          />
          <YAxis
            yAxisId="freq"
            type="number"
            domain={[0, 1]}
            ticks={[0, 0.25, 0.5, 0.75, 1]}
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            label={{
              value: "observed frequency",
              angle: -90,
              position: "insideLeft",
              style: { fill: "#8b96ad", fontSize: 11, textAnchor: "middle" },
            }}
          />
          <YAxis yAxisId="count" orientation="right" hide domain={[0, maxN * 3]} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#12161f",
              border: "1px solid #323b4f",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelFormatter={() => ""}
            formatter={(value: number, name: string) => [
              name === "n" ? String(value) : Number(value).toFixed(3),
              name,
            ]}
          />

          {/* faint bars for bin counts */}
          <Bar
            yAxisId="count"
            dataKey="n"
            name="n"
            fill={color}
            fillOpacity={0.12}
            isAnimationActive={false}
            barSize={24}
          />

          {/* perfect-calibration diagonal */}
          <ReferenceLine
            yAxisId="freq"
            segment={[
              { x: 0, y: 0 },
              { x: 1, y: 1 },
            ]}
            stroke="#6b7280"
            strokeDasharray="6 4"
          />

          <Scatter
            yAxisId="freq"
            data={points}
            dataKey="frequency"
            name="frequency"
            fill={color}
            isAnimationActive={false}
            shape={(props: unknown) => {
              const { cx, cy, payload } = props as {
                cx?: number;
                cy?: number;
                payload?: DiagramPoint;
              };
              if (cx === undefined || cy === undefined || !payload) return <g />;
              return (
                <circle
                  cx={cx}
                  cy={cy}
                  r={dotRadius(payload.n, maxN)}
                  fill={color}
                  fillOpacity={0.85}
                  stroke="#0a0c12"
                  strokeWidth={1}
                />
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
