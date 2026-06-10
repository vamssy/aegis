"use client";

import { Line, LineChart, ResponsiveContainer, YAxis } from "recharts";

export default function Sparkline({
  points,
  color,
}: {
  points: { as_of: string; brier: number }[];
  color: string;
}) {
  if (points.length < 2) {
    return <span className="text-xs text-ink-400">—</span>;
  }
  return (
    <div className="h-8 w-28">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={points} margin={{ top: 2, right: 2, bottom: 2, left: 2 }}>
          <YAxis hide domain={["dataMin", "dataMax"]} />
          <Line
            type="monotone"
            dataKey="brier"
            stroke={color}
            strokeWidth={1.5}
            dot={false}
            isAnimationActive={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
