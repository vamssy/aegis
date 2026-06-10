/**
 * lib/transcript.ts — parse the `state` jsonb of v_debate_transcript (plus the
 * flattened critic_scores / predictions jsonb arrays) into typed stages.
 *
 * The same model is reused by the live viewer, which folds v_debate_events
 * payloads into a PartialTranscript as stages stream in.
 */

export type EvidenceKind = "technical" | "fundamental" | "news" | "memory";

export interface EvidenceItem {
  kind: EvidenceKind | string;
  source_ref: string;
  description: string;
}

export interface Claim {
  claim_type: string;
  direction: "above" | "below" | string;
  threshold_pct: number;
  horizon_days: number;
}

export interface DraftPrediction extends Claim {
  ticker: string;
  probability: number;
  evidence: EvidenceItem[];
  reasoning_summary: string;
}

export interface Proposal {
  agentId: string;
  thesis: string;
  draft: DraftPrediction;
  reflectionNote: string | null;
  fabricationFlag: boolean;
}

export interface Rebuttal {
  attacker: string;
  targetAgent: string;
  targetEvidenceRef: string;
  attack: string;
  severity: number;
}

export interface RevisionResponse {
  targetAgent: string;
  accepted: boolean;
  justification: string;
}

export interface Revision {
  agentId: string;
  pInitial: number | null;
  pFinal: number | null;
  revisionNote: string;
  responses: RevisionResponse[];
  final: DraftPrediction | null;
  fabricationFlag: boolean;
}

export interface RubricItem {
  score: number;
  justification: string;
}

export interface CriticScore {
  agentId: string;
  rubric: Record<string, RubricItem>;
  composite: number;
  criticModel: string;
}

export interface HouseView {
  memo: string;
  claim: Claim | null;
  weights: Record<string, number>;
  probability: number | null;
  alignedProbabilities: Record<string, number>;
}

export interface PredictionRecord {
  id: string;
  agentId: string;
  claimType: string;
  direction: string;
  thresholdPct: number | null;
  horizonDays: number | null;
  probability: number | null;
  pInitial: number | null;
  referenceClose: number | null;
  resolveOn: string | null;
  evidence: EvidenceItem[];
  reasoningSummary: string;
  fabricationFlag: boolean;
  promptVersion: string | null;
  weightsSnapshot: Record<string, number> | null;
  outcome: "TRUE" | "FALSE" | "VOID" | null;
  actualValue: number | null;
  resolvedAt: string | null;
}

export interface Transcript {
  ticker: string;
  asOf: string;
  status: string;
  referenceClose: number | null;
  proposals: Proposal[];
  rebuttals: Rebuttal[];
  revisions: Revision[];
  criticScores: CriticScore[];
  house: HouseView | null;
  predictions: PredictionRecord[];
  errors: string[];
}

/* ------------------------------ helpers ------------------------------ */

type J = Record<string, unknown>;

function obj(v: unknown): J {
  return v !== null && typeof v === "object" && !Array.isArray(v) ? (v as J) : {};
}

function arr(v: unknown): unknown[] {
  return Array.isArray(v) ? v : [];
}

function str(v: unknown, fallback = ""): string {
  return typeof v === "string" ? v : fallback;
}

function numOrNull(v: unknown): number | null {
  if (v === null || v === undefined) return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function bool(v: unknown): boolean {
  return v === true;
}

function numRecord(v: unknown): Record<string, number> {
  const out: Record<string, number> = {};
  for (const [k, val] of Object.entries(obj(v))) {
    const n = numOrNull(val);
    if (n !== null) out[k] = n;
  }
  return out;
}

export function parseEvidence(v: unknown): EvidenceItem[] {
  return arr(v).map((e) => {
    const o = obj(e);
    return {
      kind: str(o.kind, "technical"),
      source_ref: str(o.source_ref),
      description: str(o.description),
    };
  });
}

export function parseDraft(v: unknown): DraftPrediction | null {
  const o = obj(v);
  if (Object.keys(o).length === 0) return null;
  return {
    ticker: str(o.ticker),
    claim_type: str(o.claim_type),
    direction: str(o.direction),
    threshold_pct: numOrNull(o.threshold_pct) ?? 0,
    horizon_days: numOrNull(o.horizon_days) ?? 0,
    probability: numOrNull(o.probability) ?? 0,
    evidence: parseEvidence(o.evidence),
    reasoning_summary: str(o.reasoning_summary),
  };
}

export function parseProposalEntry(agentId: string, v: unknown): Proposal | null {
  const entry = obj(v);
  const prop = obj(entry.proposal);
  const draft = parseDraft(prop.draft);
  if (!draft) return null;
  return {
    agentId,
    thesis: str(prop.thesis),
    draft,
    reflectionNote:
      typeof prop.reflection_note === "string" && prop.reflection_note.length > 0
        ? prop.reflection_note
        : null,
    fabricationFlag: bool(entry.fabrication_flag),
  };
}

export function parseRebuttalList(attacker: string, v: unknown): Rebuttal[] {
  return arr(v).map((r) => {
    const o = obj(r);
    return {
      attacker,
      targetAgent: str(o.target_agent),
      targetEvidenceRef: str(o.target_evidence_ref),
      attack: str(o.attack),
      severity: numOrNull(o.severity) ?? 0,
    };
  });
}

export function parseRevisionEntry(agentId: string, v: unknown): Revision {
  const o = obj(v);
  return {
    agentId,
    pInitial: numOrNull(o.p_initial),
    pFinal: numOrNull(o.p_final),
    revisionNote: str(o.revision_note),
    responses: arr(o.responses).map((r) => {
      const ro = obj(r);
      return {
        targetAgent: str(ro.target_agent),
        accepted: bool(ro.accepted),
        justification: str(ro.justification),
      };
    }),
    final: parseDraft(o.final),
    fabricationFlag: bool(o.fabrication_flag),
  };
}

export function parseRubric(v: unknown): Record<string, RubricItem> {
  const out: Record<string, RubricItem> = {};
  for (const [dim, item] of Object.entries(obj(v))) {
    const io = obj(item);
    out[dim] = {
      score: numOrNull(io.score) ?? 0,
      justification: str(io.justification),
    };
  }
  return out;
}

export function parseHouse(v: unknown): HouseView | null {
  const o = obj(v);
  if (Object.keys(o).length === 0) return null;
  const claimObj = obj(o.claim);
  const claim: Claim | null =
    Object.keys(claimObj).length > 0
      ? {
          claim_type: str(claimObj.claim_type),
          direction: str(claimObj.direction),
          threshold_pct: numOrNull(claimObj.threshold_pct) ?? 0,
          horizon_days: numOrNull(claimObj.horizon_days) ?? 0,
        }
      : null;
  return {
    memo: str(o.memo),
    claim,
    weights: numRecord(o.weights),
    probability: numOrNull(o.probability),
    alignedProbabilities: numRecord(o.aligned_probabilities),
  };
}

/* ------------------------- main entry points ------------------------- */

export function parsePredictions(predictionsJson: unknown): PredictionRecord[] {
  return arr(predictionsJson).map((p) => {
    const o = obj(p);
    const outcome = str(o.outcome) || null;
    return {
      id: str(o.id),
      agentId: str(o.agent_id),
      claimType: str(o.claim_type),
      direction: str(o.direction),
      thresholdPct: numOrNull(o.threshold_pct),
      horizonDays: numOrNull(o.horizon_days),
      probability: numOrNull(o.probability),
      pInitial: numOrNull(o.p_initial),
      referenceClose: numOrNull(o.reference_close),
      resolveOn: str(o.resolve_on) || null,
      evidence: parseEvidence(o.evidence),
      reasoningSummary: str(o.reasoning_summary),
      fabricationFlag: bool(o.fabrication_flag),
      promptVersion: str(o.prompt_version) || null,
      weightsSnapshot:
        o.weights_snapshot != null ? numRecord(o.weights_snapshot) : null,
      outcome: outcome === "TRUE" || outcome === "FALSE" || outcome === "VOID" ? outcome : null,
      actualValue: numOrNull(o.actual_value),
      resolvedAt: str(o.resolved_at) || null,
    };
  });
}

export function parseCriticScores(criticJson: unknown): CriticScore[] {
  return arr(criticJson).map((c) => {
    const o = obj(c);
    return {
      agentId: str(o.agent_id),
      rubric: parseRubric(o.rubric),
      composite: numOrNull(o.composite) ?? 0,
      criticModel: str(o.critic_model),
    };
  });
}

const AGENT_ORDER = ["technical", "fundamental", "sentiment", "house"];

function byAgentOrder(a: { agentId: string }, b: { agentId: string }): number {
  return AGENT_ORDER.indexOf(a.agentId) - AGENT_ORDER.indexOf(b.agentId);
}

export function parseTranscript(
  state: unknown,
  criticScoresJson: unknown,
  predictionsJson: unknown
): Transcript {
  const s = obj(state);

  const proposals = Object.entries(obj(s.proposals))
    .map(([agentId, v]) => parseProposalEntry(agentId, v))
    .filter((p): p is Proposal => p !== null)
    .sort(byAgentOrder);

  const rebuttals = Object.entries(obj(s.rebuttals)).flatMap(([attacker, v]) =>
    parseRebuttalList(attacker, v)
  );

  const revisions = Object.entries(obj(s.revisions))
    .map(([agentId, v]) => parseRevisionEntry(agentId, v))
    .sort(byAgentOrder);

  // Prefer the flattened critic_scores column; fall back to state.critic.
  let criticScores = parseCriticScores(criticScoresJson);
  if (criticScores.length === 0) {
    criticScores = Object.entries(obj(s.critic)).map(([agentId, v]) => {
      const o = obj(v);
      return {
        agentId,
        rubric: parseRubric(o.rubric),
        composite: numOrNull(o.composite) ?? 0,
        criticModel: str(o.critic_model),
      };
    });
  }
  criticScores.sort(byAgentOrder);

  const predictions = parsePredictions(predictionsJson).sort(byAgentOrder);

  return {
    ticker: str(s.ticker),
    asOf: str(s.as_of),
    status: str(s.status),
    referenceClose: numOrNull(s.reference_close),
    proposals,
    rebuttals,
    revisions,
    criticScores,
    house: parseHouse(s.house),
    predictions,
    errors: arr(s.errors).map((e) => (typeof e === "string" ? e : JSON.stringify(e))),
  };
}

/* ----------------------- live event folding -------------------------- */

export interface DebateEvent {
  id: number;
  debate_id: string;
  seq: number;
  stage: string;
  agent_id: string | null;
  payload: unknown;
  created_at: string;
}

/**
 * Fold an ordered, deduped stream of debate_events into the same Transcript
 * model so the live viewer reuses the debate components. Payload shapes are
 * handled defensively: each stage event may carry the per-agent object the
 * engine persists into `state` for that stage.
 */
export function foldEvents(events: DebateEvent[], ticker: string): Transcript {
  const t: Transcript = {
    ticker,
    asOf: "",
    status: "running",
    referenceClose: null,
    proposals: [],
    rebuttals: [],
    revisions: [],
    criticScores: [],
    house: null,
    predictions: [],
    errors: [],
  };

  for (const ev of events) {
    const payload = obj(ev.payload);
    const agentId = ev.agent_id ?? str(payload.agent_id) ?? "";

    switch (ev.stage) {
      case "propose": {
        // payload may be {proposal: {...}} or the proposal object itself
        const parsed =
          parseProposalEntry(agentId, payload) ??
          parseProposalEntry(agentId, { proposal: payload });
        if (parsed) {
          t.proposals = t.proposals.filter((p) => p.agentId !== parsed.agentId);
          t.proposals.push(parsed);
          t.proposals.sort(byAgentOrder);
        }
        break;
      }
      case "rebut": {
        const list = Array.isArray(ev.payload)
          ? parseRebuttalList(agentId, ev.payload)
          : parseRebuttalList(agentId, payload.rebuttals ?? [payload]);
        const valid = list.filter((r) => r.targetAgent.length > 0);
        t.rebuttals = t.rebuttals.filter((r) => r.attacker !== agentId).concat(valid);
        break;
      }
      case "revise": {
        const rev = parseRevisionEntry(agentId, payload);
        t.revisions = t.revisions.filter((r) => r.agentId !== agentId);
        t.revisions.push(rev);
        t.revisions.sort(byAgentOrder);
        break;
      }
      case "critique": {
        const entries = payload.rubric
          ? [{ agentId, rubric: parseRubric(payload.rubric), composite: numOrNull(payload.composite) ?? 0, criticModel: str(payload.critic_model) }]
          : Object.entries(payload).map(([aid, v]) => {
              const o = obj(v);
              return {
                agentId: aid,
                rubric: parseRubric(o.rubric),
                composite: numOrNull(o.composite) ?? 0,
                criticModel: str(o.critic_model),
              };
            });
        for (const e of entries) {
          if (Object.keys(e.rubric).length === 0) continue;
          t.criticScores = t.criticScores.filter((c) => c.agentId !== e.agentId);
          t.criticScores.push(e);
        }
        t.criticScores.sort(byAgentOrder);
        break;
      }
      case "synthesize": {
        t.house = parseHouse(payload.house ?? payload) ?? t.house;
        t.status = "complete";
        break;
      }
      default:
        break;
    }
  }

  return t;
}
