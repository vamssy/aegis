import "server-only";
import postgres from "postgres";

/**
 * Lazy, server-only postgres.js client.
 *
 * The connection is created on first query (request time), never at module
 * load — `next build` succeeds with a dummy DATABASE_URL because every data
 * page is `force-dynamic` and no query runs during the build.
 */
let client: postgres.Sql | null = null;

export function sql(): postgres.Sql {
  if (!client) {
    const dsn =
      process.env.DATABASE_URL ?? "postgresql://aegis:aegis@localhost:5434/aegis";
    client = postgres(dsn, {
      max: 5,
      idle_timeout: 30,
      connect_timeout: 5,
      prepare: false,
    });
  }
  return client;
}

/** Coerce a postgres.js numeric (returned as string) to number, or null. */
export function num(v: unknown): number | null {
  if (v === null || v === undefined) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

/** Coerce, throwing-free, with a 0 fallback for NOT NULL int columns. */
export function int(v: unknown): number {
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}
