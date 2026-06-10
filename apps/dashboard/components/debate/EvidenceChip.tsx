import type { EvidenceItem } from "@/lib/transcript";

const KIND_STYLE: Record<string, { cls: string; icon: string }> = {
  technical: { cls: "border-indigo-700/50 bg-indigo-900/20 text-indigo-300", icon: "📈" },
  fundamental: { cls: "border-amber-700/50 bg-amber-900/20 text-amber-300", icon: "🏛" },
  news: { cls: "border-pink-700/50 bg-pink-900/20 text-pink-300", icon: "📰" },
  memory: { cls: "border-emerald-700/50 bg-emerald-900/20 text-emerald-300", icon: "🧠" },
};

export default function EvidenceChip({
  evidence,
  highlighted = false,
}: {
  evidence: EvidenceItem;
  highlighted?: boolean;
}) {
  const style = KIND_STYLE[evidence.kind] ?? {
    cls: "border-ink-600 bg-ink-800 text-ink-300",
    icon: "•",
  };
  return (
    <span
      className={`chip max-w-full ${style.cls} ${
        highlighted ? "ring-2 ring-rose-500/70" : ""
      }`}
      title={`source: ${evidence.source_ref}`}
    >
      <span aria-hidden>{style.icon}</span>
      <span className="truncate">{evidence.description}</span>
    </span>
  );
}
