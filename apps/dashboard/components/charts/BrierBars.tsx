"use client";

import {
  Bar,
  CartesianGrid,
  ComposedChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { BASELINE_COLOR } from "@/lib/colors";

export interface BrierBarDatum {
  label: string;
  brier: number | null;
  n: number;
  insufficient: boolean;
}

/** Brier by sector / horizon. Bars with n < 30 are hatched gray. */
export default function BrierBars({
  data,
  color,
}: {
  data: BrierBarDatum[];
  color: string;
}) {
  if (data.length === 0) {
    return (
      <div className="flex h-48 items-center justify-center text-sm text-ink-400">
        No per-window scores yet.
      </div>
    );
  }
  return (
    <div className="h-[260px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 28, left: 8 }}>
          <CartesianGrid stroke="#222938" strokeDasharray="3 3" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fill: "#8b96ad", fontSize: 10 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            angle={-30}
            textAnchor="end"
            interval={0}
          />
          <YAxis
            tick={{ fill: "#8b96ad", fontSize: 11 }}
            tickLine={false}
            axisLine={{ stroke: "#323b4f" }}
            tickFormatter={(v: number) => v.toFixed(2)}
            domain={[0, "auto"]}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "#12161f",
              border: "1px solid #323b4f",
              borderRadius: 8,
              fontSize: 12,
            }}
            formatter={(value: number, _name: string, entry) => {
              const p = entry?.payload as BrierBarDatum | undefined;
              const suffix = p
                ? p.insufficient
                  ? ` (n=${p.n}, insufficient)`
                  : ` (n=${p.n})`
                : "";
              return [`${Number(value).toFixed(3)}${suffix}`, "Brier"];
            }}
          />
          <ReferenceLine y={0.25} stroke={BASELINE_COLOR} strokeDasharray="6 4" />
          <Bar
            dataKey="brier"
            isAnimationActive={false}
            radius={[3, 3, 0, 0]}
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            shape={(props: any) => {
              const { x, y, width, height, payload } = props as {
                x: number;
                y: number;
                width: number;
                height: number;
                payload: BrierBarDatum;
              };
              return (
                <rect
                  x={x}
                  y={y}
                  width={width}
                  height={Math.max(0, height)}
                  rx={3}
                  fill={payload.insufficient ? "#323b4f" : color}
                  fillOpacity={payload.insufficient ? 0.5 : 0.85}
                />
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
