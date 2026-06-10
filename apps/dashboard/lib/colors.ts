/** Fixed agent identity map — single source of truth for colors and names. */

export type AgentId = "technical" | "fundamental" | "sentiment" | "house";

export const AGENT_COLORS: Record<string, string> = {
  technical: "#6366f1",
  fundamental: "#f59e0b",
  sentiment: "#ec4899",
  house: "#10b981",
};

export const AGENT_NAMES: Record<string, string> = {
  technical: "Graham",
  fundamental: "Buffett",
  sentiment: "Lynch",
  house: "Dalio",
  critic: "Critic",
};

/** Baselines are gray + dashed everywhere. */
export const BASELINE_COLOR = "#6b7280";

export const ANALYST_IDS: AgentId[] = ["technical", "fundamental", "sentiment"];
export const AGENT_IDS: AgentId[] = ["technical", "fundamental", "sentiment", "house"];

export function agentColor(id: string): string {
  return AGENT_COLORS[id] ?? BASELINE_COLOR;
}

export function agentName(id: string): string {
  return AGENT_NAMES[id] ?? id;
}
