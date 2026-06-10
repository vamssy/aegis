/** Experiment scoping: every page reads ?exp=, defaulting from env. */

export const DEFAULT_EXPERIMENT =
  process.env.NEXT_PUBLIC_DEFAULT_EXPERIMENT ?? "demo-replay";

type SearchParams = Record<string, string | string[] | undefined>;

export function resolveExperiment(searchParams?: SearchParams): string {
  const raw = searchParams?.exp;
  const exp = Array.isArray(raw) ? raw[0] : raw;
  return exp && exp.length > 0 ? exp : DEFAULT_EXPERIMENT;
}

/** Append the current experiment to an internal href. */
export function withExp(href: string, exp: string): string {
  const sep = href.includes("?") ? "&" : "?";
  return `${href}${sep}exp=${encodeURIComponent(exp)}`;
}
