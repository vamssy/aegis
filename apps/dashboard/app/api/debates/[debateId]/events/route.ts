import { NextRequest, NextResponse } from "next/server";
import { getDebateEvents } from "@/lib/data/events";

export const dynamic = "force-dynamic";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** GET /api/debates/[debateId]/events?since=<seq> — polled by the live viewer. */
export async function GET(
  req: NextRequest,
  ctx: { params: Promise<{ debateId: string }> }
) {
  const { debateId } = await ctx.params;
  if (!UUID_RE.test(debateId)) {
    return NextResponse.json({ error: "invalid debate id" }, { status: 400 });
  }
  const sinceRaw = req.nextUrl.searchParams.get("since");
  const since = Number(sinceRaw ?? 0);
  if (!Number.isFinite(since) || since < 0) {
    return NextResponse.json({ error: "invalid since" }, { status: 400 });
  }

  try {
    const events = await getDebateEvents(debateId, since);
    return NextResponse.json(
      { events },
      { headers: { "Cache-Control": "no-store" } }
    );
  } catch (err) {
    return NextResponse.json(
      { error: err instanceof Error ? err.message : "query failed" },
      { status: 500 }
    );
  }
}
