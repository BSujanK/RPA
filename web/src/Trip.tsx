import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import type { Citation, Step } from "./api";
import { Down } from "./icons";
import { Blocks } from "./markdown";
import { entering, fading, rise } from "./motion";
import { type Run, describe, isLookup, plural, tokens } from "./run";

const VERDICT = {
  answered: "",
  partial: "Part of this could not be supported by the papers. Check the marked quotes.",
  not_found: "The papers do not answer this.",
  unsupported: "No quote behind this answer was found in the papers. Do not rely on it.",
} as const;

interface Props { run: Run; name: (id: string) => string; onStop: () => void; onRetry: () => void; onCite: (c: Citation) => void; onHover: (c: Citation | null) => void; open: Citation | null }

export function Trip({ run, name, onStop, onRetry, onCite, onHover, open }: Props) {
  const { result, phase } = run, running = phase === "running";
  const [shown, setShown] = useState(true);
  useEffect(() => setShown(running || phase === "failed"), [running, phase]);
  const cites = result?.answer.citations ?? [], by = new Map(cites.map(c => [c.n, c]));
  const now = run.live ?? null, title = now ? describe(now, true, name).title : "Setting off";

  return (
    <article className="trip" aria-busy={running}>
      <motion.h1 {...rise()} data-long={run.question.length > 140 || undefined}>{run.question}</motion.h1>

      <div className="progress">
        {running ? (
          <><p className="shimmer" role="status">{title}</p><Clock since={run.began} /><button type="button" className="quiet" onClick={onStop}>Stop</button></>
        ) : result ? (
          <button type="button" className="recap" aria-expanded={shown} onClick={() => setShown(!shown)}>
            <span>{plural(result.tool_calls, "lookup")}</span><span>{result.seconds.toFixed(1)} s</span><span>{plural(tokens(result), "token")}</span><span>${result.usage.cost_usd.toFixed(4)}</span>
            <motion.i animate={{ rotate: shown ? 180 : 0 }} transition={fading}><Down /></motion.i>
          </button>
        ) : <p>{phase === "stopped" ? "Stopped" : "The search ended early"}</p>}
      </div>

      <AnimatePresence initial={false}>
        {shown && (run.steps.length > 0 || now) && (
          <motion.ol className="trail" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={entering}>
            {run.steps.map((s, i) => <Line key={s.i} step={s} n={run.steps.slice(0, i + 1).filter(isLookup).length} name={name} />)}
            {now && <Line key={now.i} step={now} n={run.steps.filter(isLookup).length + 1} name={name} live />}
          </motion.ol>
        )}
      </AnimatePresence>

      {(phase === "failed" || phase === "stopped") && (
        <motion.div className={phase === "failed" ? "notice bad" : "notice"} role="alert" {...rise()}>
          <p>{phase === "failed" ? run.error : "You stopped this question before it was answered."}</p>
          <button type="button" className="quiet" onClick={onRetry}>Ask again</button>
        </motion.div>
      )}

      {result && (
        <>
          {VERDICT[result.answer.status] && <motion.p className={`notice ${result.answer.status}`} role="status" {...rise()}>{VERDICT[result.answer.status]}</motion.p>}
          <div className="answer">
            <Blocks source={result.answer.text}
              wrap={(node, i) => <motion.div key={i} {...rise(Math.min(i, 8) * 0.07)}>{node}</motion.div>}
              cite={(n, key) => {
                const c = by.get(n);
                return c ? <button key={key} type="button" className={c.verified ? "ref" : "ref bad"} data-open={open?.n === n || undefined} onClick={() => onCite(c)}
                  onPointerEnter={() => onHover(c)} onPointerLeave={() => onHover(null)} aria-label={`Quote ${n}: show it in ${name(c.paper_id)}`}>{n}</button> : <sup key={key}>{n}</sup>;
              }} />
          </div>
          {cites.length > 0 && (
            <motion.section className="quotes" {...rise(0.25)}>
              <h2>Quoted from the papers</h2>
              <ol>
                {cites.map((c, i) => (
                  <li key={`${c.n}-${i}`}>
                    <button type="button" className={c.verified ? "quote" : "quote bad"} data-open={open === c || undefined} disabled={!c.page || !c.paper_id} onClick={() => onCite(c)} onPointerEnter={() => onHover(c)} onPointerLeave={() => onHover(null)}>
                      <b>{c.n}</b>
                      <span className="words"><q style={{ animationDelay: `${0.5 + i * 0.12}s` }}>{c.quote}</q></span>
                      {!c.verified && <em>These words were not found in the paper.</em>}
                      {c.warning && <em>{c.warning}</em>}
                      <small>{name(c.paper_id) || "Unknown paper"}{c.section && `, ${c.section.split(" > ").pop()}`}{c.page > 0 && `, page ${c.page}`}</small>
                    </button>
                  </li>
                ))}
              </ol>
            </motion.section>
          )}
        </>
      )}
    </article>
  );
}

function Line({ step, n, name, live = false }: { step: Step; n: number; name: (id: string) => string; live?: boolean }) {
  const { title, note } = describe(step, live, name), stop = isLookup(step);
  return (
    <motion.li className={stop ? "stop" : "between"} data-live={live || undefined} data-failed={!!step.error || undefined} {...rise()}>
      <span className="node" aria-hidden="true">{stop ? n : ""}</span>
      <p>{title}{note && <small>{note}</small>}</p>
    </motion.li>
  );
}

function Clock({ since }: { since: number }) {
  const [now, setNow] = useState(since);
  useEffect(() => { const t = setInterval(() => setNow(performance.now()), 200); return () => clearInterval(t); }, []);
  return <span className="clock" aria-hidden="true">{Math.max(0, (now - since) / 1000).toFixed(0)} s</span>;
}
