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
    // Hosted Postgres (Neon, Supabase, Vercel Postgres) requires SSL; local
    // Docker does not. Detect by host so the same code works in both places.
    const isLocal = dsn.includes("localhost") || dsn.includes("127.0.0.1");
    client = postgres(dsn, {
      // Serverless-friendly: small pool per function instance, no prepared
      // statements (transaction-pooler endpoints don't support them).
      max: 3,
      idle_timeout: 20,
      connect_timeout: 10,
      prepare: false,
      ssl: isLocal ? false : "require",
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
