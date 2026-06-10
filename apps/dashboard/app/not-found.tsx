import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
      <div className="text-5xl font-bold text-ink-600">404</div>
      <p className="text-ink-300">
        That page, session, debate, or agent does not exist in this experiment.
      </p>
      <Link
        href="/"
        className="rounded-lg border border-ink-600 bg-ink-800 px-4 py-2 text-sm text-ink-100 hover:border-agent-technical"
      >
        Back to the scoreboard
      </Link>
    </div>
  );
}
