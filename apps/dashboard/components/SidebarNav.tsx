"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { AGENT_IDS, agentColor, agentName } from "@/lib/colors";
import { DEFAULT_EXPERIMENT } from "@/lib/experiment";

const NAV: { href: string; label: string; submenu?: boolean }[] = [
  { href: "/", label: "Scoreboard" },
  { href: "/sessions", label: "Sessions" },
  { href: "/live", label: "Live" },
  { href: "/agents", label: "Agents", submenu: true },
  { href: "/research", label: "Research" },
  { href: "/evolution", label: "Evolution" },
  { href: "/methodology", label: "Methodology" },
];

export default function SidebarNav() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const exp = searchParams.get("exp") ?? DEFAULT_EXPERIMENT;
  const withExp = (href: string) => `${href}?exp=${encodeURIComponent(exp)}`;

  const isActive = (href: string) =>
    href === "/" ? pathname === "/" : pathname.startsWith(href);

  return (
    <nav className="flex flex-col gap-0.5 px-3 py-4">
      {NAV.map((item) => (
        <div key={item.href}>
          {item.submenu ? (
            <div
              className={`rounded-lg px-3 py-2 text-sm font-medium ${
                isActive(item.href) ? "text-ink-100" : "text-ink-300"
              }`}
            >
              {item.label}
            </div>
          ) : (
            <Link
              href={withExp(item.href)}
              className={`block rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive(item.href)
                  ? "bg-ink-700/60 text-ink-100"
                  : "text-ink-300 hover:bg-ink-800 hover:text-ink-100"
              }`}
            >
              {item.label}
            </Link>
          )}
          {item.submenu && (
            <div className="ml-3 flex flex-col gap-0.5 border-l border-ink-700/60 pl-2">
              {AGENT_IDS.map((id) => (
                <Link
                  key={id}
                  href={withExp(`/agents/${id}`)}
                  className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition-colors ${
                    pathname === `/agents/${id}`
                      ? "bg-ink-700/60 text-ink-100"
                      : "text-ink-300 hover:bg-ink-800 hover:text-ink-100"
                  }`}
                >
                  <span
                    className="inline-block h-2 w-2 rounded-full"
                    style={{ backgroundColor: agentColor(id) }}
                  />
                  {agentName(id)}
                </Link>
              ))}
            </div>
          )}
        </div>
      ))}
    </nav>
  );
}
