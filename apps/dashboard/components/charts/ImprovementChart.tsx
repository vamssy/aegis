"use client";

import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AGENT_IDS, BASELINE_COLOR, agentColor, agentName } from "@/lib/colors";

export interface ImprovementChartPoint {
  as_of: string;
  technical: number | null;
  fundamental: number | null;
  sentiment: number | null;
  house: number | null;
  baserate: number | null;
  house_ci: [number, number] | null;
}

export default function ImprovementChart({ data }: { data: ImprovementChartPoint[] }) {
  if (data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-ink-400">
        No rolling-window scores yet for this experiment.
      </div>
    );
  }

  return (
    <div className="h-[380px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
          <CartesianGrid stroke="#222938" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="as_of"
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            minTickGap={48}
          />
          <YAxis
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            domain={["auto", "auto"]}
            tickFormatter={(v: number) => v.toFixed(3)}
            label={{
              value: "30-window rolling Brier (lower is better)",
              angle: -90,
              position: "insideLeft",
              style: { fill: "#8b96ad", fontSize: 11, textAnchor: "middle" },
            }}
            width={70}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#12161f",
              border: "1px solid #323b4f",
              borderRadius: 8,
              fontSize: 12,
            }}
            labelStyle={{ color: "#b6bfd1" }}
            formatter={(value: number | [number, number], name: string) => {
              if (Array.isArray(value))
                return [`${value[0].toFixed(3)} – ${value[1].toFixed(3)}`, name];
              return [Number(value).toFixed(3), name];
            }}
          />
          <Legend wrapperStyle={{ fontSize: 12 }} />

          {/* coin-flip baseline */}
          <ReferenceLine
            y={0.25}
            stroke={BASELINE_COLOR}
            strokeDasharray="6 4"
            label={{
              value: "coin flip (0.25)",
              position: "insideTopRight",
              fill: BASELINE_COLOR,
              fontSize: 11,
            }}
          />

          {/* house 90% CI band */}
          <Area
            type="monotone"
            dataKey="house_ci"
            name="House 90% CI"
            stroke="none"
            fill={agentColor("house")}
            fillOpacity={0.12}
            connectNulls
            isAnimationActive={false}
            legendType="none"
            tooltipType="none"
          />

          {/* base-rate baseline as dashed gray series */}
          <Line
            type="monotone"
            dataKey="baserate"
            name="base-rate baseline"
            stroke={BASELINE_COLOR}
            strokeDasharray="5 5"
            strokeWidth={1.5}
            dot={false}
            connectNulls
            isAnimationActive={false}
          />

          {AGENT_IDS.map((id) => (
            <Line
              key={id}
              type="monotone"
              dataKey={id}
              name={agentName(id)}
              stroke={agentColor(id)}
              strokeWidth={id === "house" ? 3 : 1.75}
              dot={false}
              connectNulls
              isAnimationActive={false}
            />
          ))}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
