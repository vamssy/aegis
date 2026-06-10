/**
 * Static methodology page, written like a model card (FR-DASH-5).
 * If docs/methodology.md is added to the repo later, this page can render it
 * instead; until then the operative content lives here.
 */

function H2({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-2 mt-10 border-b border-ink-700/60 pb-2 text-lg font-semibold text-ink-100 first:mt-0">
      {children}
    </h2>
  );
}

function P({ children }: { children: React.ReactNode }) {
  return <p className="mb-3 text-sm leading-relaxed text-ink-300">{children}</p>;
}

function Code({ children }: { children: React.ReactNode }) {
  return (
    <code className="rounded bg-ink-800 px-1.5 py-0.5 font-mono text-[12px] text-ink-100">
      {children}
    </code>
  );
}

function Block({ children }: { children: React.ReactNode }) {
  return (
    <pre className="mb-3 overflow-x-auto rounded-lg border border-ink-700/60 bg-ink-900 p-3 font-mono text-[12px] leading-relaxed text-ink-200">
      {children}
    </pre>
  );
}

export default function MethodologyPage() {
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="text-2xl font-bold">Methodology</h1>
      <p className="mt-1 text-sm text-ink-400">
        How Aegis predictions are defined, scored, baselined, and audited. Written like a
        model card, because that is what this page is.
      </p>

      <H2>The prediction schema</H2>
      <P>
        Every claim any agent makes is a single falsifiable record, the atomic unit of
        the whole system:
      </P>
      <Block>{`{
  ticker, as_of,
  claim_type:    CLOSE_VS_REFERENCE | TOUCH_WITHIN_HORIZON,
  direction:     above | below,
  threshold_pct: e.g. ±2.0,
  horizon_days:  3 | 5 | 10 | 21  (trading days),
  probability:   clamped to [0.05, 0.95],
  reference_close, resolve_on, evidence[], reasoning_summary
}`}</Block>
      <P>
        Probabilities are clamped to <Code>[0.05, 0.95]</Code>: an agent is never allowed
        to claim certainty, which keeps log loss finite and forces calibration to be
        earned in the interior of the scale. Predictions and resolutions are
        append-only — nothing is ever edited after commit.
      </P>

      <H2>Scoring: Brier, log loss, ECE</H2>
      <P>
        For a prediction with probability <Code>p</Code> and binary outcome{" "}
        <Code>o ∈ {"{0, 1}"}</Code>:
      </P>
      <Block>{`Brier     = (p − o)²                    (0 best, 1 worst; coin flip ≈ 0.25)
Log loss  = −[o·ln(p) + (1−o)·ln(1−p)]
ECE       = Σ_b (n_b / N) · |conf_b − freq_b|   over 10 probability bins`}</Block>
      <P>
        Expected Calibration Error (ECE) buckets predictions into ten confidence bins
        and compares each bin&rsquo;s mean stated confidence with its observed outcome
        frequency — the reliability diagrams on agent pages plot exactly these bins.
      </P>

      <H2>Count-based rolling windows</H2>
      <P>
        Headline metrics use windows of the <em>last N resolved predictions</em> (30 by
        default; also 60/90, all-time, per-sector, per-horizon) rather than calendar
        windows, so each point aggregates the same amount of evidence regardless of how
        many sessions ran that week. A metric is only displayed once its window holds at
        least 30 resolved predictions; below that the dashboard shows an{" "}
        <em>insufficient data</em> badge instead of a number.
      </P>

      <H2>The two baselines</H2>
      <P>
        Agents must beat two reference forecasters evaluated on <em>identical claim
        sets</em>:
      </P>
      <ul className="mb-3 list-inside list-disc text-sm leading-relaxed text-ink-300">
        <li>
          <strong className="text-ink-100">Coin flip</strong> — always 0.5, a constant
          Brier of 0.25. Shown as the dashed horizontal line on the improvement chart.
        </li>
        <li>
          <strong className="text-ink-100">Base-rate forecaster</strong> — predicts the
          historical frequency of each claim type (e.g. &ldquo;closes above +2% in 5
          days&rdquo; happens x% of the time). This is the harder baseline: it knows the
          odds, just not the situation. &ldquo;Skill vs base rate&rdquo; on the
          scoreboard is <Code>1 − Brier_agent / Brier_baserate</Code>.
        </li>
      </ul>

      <H2>VOID rules</H2>
      <P>
        A prediction is resolved <Code>VOID</Code> (excluded from all scoring, never
        silently dropped) when reality refuses to grade it: the resolution price is
        missing or the instrument is delisted, or trading was halted for more than 50%
        of the claim horizon. VOIDs are visible on debate pages as gray stamps so the
        exclusions are auditable.
      </P>

      <H2>Confidence intervals and the improvement claim</H2>
      <P>
        All interval estimates are bootstrap CIs: resample the window&rsquo;s resolved
        predictions with replacement, recompute the metric, take the 5th/95th
        percentiles. The project claims an agent <em>improved</em> only when the 90% CI
        of the before/after Brier difference excludes zero — the same rule the prompt
        evolution harness uses before deploying a new prompt version.
      </P>

      <H2>Point-in-time discipline and lookahead tests</H2>
      <P>
        All market data flows through a DataBroker that only serves information stamped
        on or before the debate&rsquo;s <Code>as_of</Code> date — prices, news,
        fundamentals are all point-in-time snapshots. The test suite includes lookahead
        tests that replay historical days and assert the broker cannot return anything
        from the future; a violation fails CI, not just a metric.
      </P>

      <H2>Contamination disclosures</H2>
      <P>
        Replay results must be discounted: the language models were trained on text that
        includes the replayed period, so an agent may &ldquo;remember&rdquo; what
        happened rather than reason. Mitigations, in increasing order of strength:
        prompts never reveal that a replay is historical; blind mode strips absolute
        dates and rebases prices so the period is harder to recognize; and the{" "}
        <strong className="text-ink-100">live forward ledger is the only real
        proof</strong> — predictions committed before outcomes exist cannot be
        contaminated. Replay exists to exercise the machinery; the live experiment is
        the experiment.
      </P>

      <H2>Independence caveat</H2>
      <P>
        Predictions are not independent samples: a session commits overlapping claims on
        correlated tickers over overlapping horizons, and one macro move can resolve
        many of them the same way. Bootstrap CIs computed over predictions therefore
        understate the true uncertainty. Read every interval here as optimistic, and the
        rolling windows as descriptive rather than inferential.
      </P>

      <H2>Disclaimer</H2>
      <P>
        Aegis is an AI-evaluation research project. It does not execute trades, manage
        assets, or provide investment, legal, or tax advice. All predictions are
        experimental outputs of language-model agents, are frequently wrong, and are
        published solely to measure and improve machine reasoning. Do not make financial
        decisions based on anything shown here.
      </P>
    </div>
  );
}
