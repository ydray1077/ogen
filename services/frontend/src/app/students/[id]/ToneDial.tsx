"use client";
import { useEffect, useRef, useState } from "react";
import { dialOptions, nearestOption } from "@/lib/plan";
import { scrollNear } from "@/lib/reveal";
import type { Plan, PlanLine, Recommendation } from "@/lib/records";
import SourcesButton from "./SourcesButton";

type Source = Recommendation["sources"][number];
const HAT_LABEL: Record<string, string> = { authoritative: "סמכותית", responsible: "אחראית", therapeutic: "טיפולית" };
/** One line per approach, so the names mean something before choosing. */
const HAT_HELP: Record<string, string> = {
  general: "ההמלצה המשולבת למקרה הזה, ומה עושים קודם.",
  authoritative: "גבול ברור ולקיחת אחריות על המעשה, בלי השפלה.",
  responsible: "בטיחות, תיאום בצוות, עבודה עם ההורים ומעקב.",
  therapeutic: "קשר עם מבוגר משמעותי, ויסות רגשי ומה עומד מאחורי ההתנהגות.",
};

const toSource = (l: PlanLine): Source => ({
  chunk_id: l.chunk_id, quote: l.quote, circular_number: l.circular_number, circular_title: l.circular_title,
  section: l.section, section_title: l.section_title, collection: l.collection, publisher: l.publisher,
});

/** Where each label sits around the dial (12, 3, 6 and 9 o'clock). */
const LABEL_POS: Record<number, React.CSSProperties> = {
  0: { top: 0, left: "50%", transform: "translateX(-50%)" },
  90: { top: "50%", right: 0, transform: "translateY(-50%)" },
  180: { bottom: 0, left: "50%", transform: "translateX(-50%)" },
  270: { top: "50%", left: 0, transform: "translateY(-50%)" },
};

/** The recommendation behind a button; a dial picks the tone: general at 12, then each tone around it. */
export default function ToneDial({ plan }: { plan: Plan & { recommendation: Recommendation } }) {
  const options = dialOptions(plan, toSource);
  const [open, setOpen] = useState(false);
  const [chosen, setChosen] = useState("general");
  const [drag, setDrag] = useState<number | null>(null);
  const face = useRef<SVGSVGElement>(null);
  const wrap = useRef<HTMLDivElement>(null);
  const current = options.find((o) => o.key === chosen) ?? options[0];
  const angle = drag ?? current.angle;
  // After a switch, the new text is brought into view (on a phone it sits below the dial). Not while dragging,
  // so the dial does not move under the finger: once it is released.
  const recBox = useRef<HTMLDivElement>(null);
  const shownKey = useRef(chosen);
  useEffect(() => {
    if (drag !== null || shownKey.current === chosen) return;
    shownKey.current = chosen;
    scrollNear(recBox.current);
  }, [chosen, drag]);

  if (!open) {
    return <div><button type="button" onClick={() => setOpen(true)}>הצגת ההמלצה</button></div>;
  }

  const angleAt = (e: React.PointerEvent) => {
    const r = face.current!.getBoundingClientRect();
    const dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    return ((Math.atan2(dx, -dy) * 180) / Math.PI + 360) % 360; // 0 at 12 o'clock, clockwise
  };
  const move = (e: React.PointerEvent) => {
    if (drag === null) return;
    const a = angleAt(e);
    setDrag(a);
    setChosen(nearestOption(options, a));
  };
  const step = (dir: 1 | -1) => {
    const avail = options.filter((o) => o.text !== null);
    const i = avail.findIndex((o) => o.key === chosen);
    const next = avail[(i + dir + avail.length) % avail.length].key;
    setChosen(next);
    // Focus follows the choice, as in any radio group, so the next arrow press starts from it.
    wrap.current?.querySelector<HTMLButtonElement>(`[data-key="${next}"]`)?.focus();
  };

  return (
    <div className="tone-dial">
      <div className="dial-intro">
        <h4>בחירת גישה</h4>
        <p className="field-help">לחצו על שם הגישה או סובבו את החוגה.</p>
        <dl className="dial-legend">
          {options.map((o) => (
            <div key={o.key} className={o.key === chosen ? "on" : undefined}>
              <dt>{o.label}</dt>
              <dd>{o.text === null ? "לא נכתבה המלצה בגישה הזו למקרה הזה." : HAT_HELP[o.key]}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="dial-wrap" ref={wrap} role="radiogroup" aria-label="גישת ההמלצה"
        onKeyDown={(e) => {
          if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); step(1); }
          if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); step(-1); }
        }}>
        <svg ref={face} viewBox="0 0 200 200" className="dial-face" aria-hidden="true"
          onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); setDrag(angleAt(e)); setChosen(nearestOption(options, angleAt(e))); }}
          onPointerMove={move}
          onPointerUp={() => setDrag(null)} onPointerCancel={() => setDrag(null)}>
          <circle cx="100" cy="100" r="92" className="dial-rim" />
          {options.map((o) => (
            <line key={o.key} x1="100" y1="14" x2="100" y2="30" transform={`rotate(${o.angle} 100 100)`}
              className={o.key === chosen ? "dial-tick on" : o.text === null ? "dial-tick off" : "dial-tick"} />
          ))}
          <g className={drag === null ? "dial-needle snap" : "dial-needle"} style={{ transform: `rotate(${angle}deg)` }}>
            <line x1="100" y1="100" x2="100" y2="34" />
            <circle cx="100" cy="34" r="5" />
          </g>
          <circle cx="100" cy="100" r="8" className="dial-hub" />
        </svg>
        {options.map((o) => (
          <button key={o.key} data-key={o.key} type="button" role="radio" aria-checked={o.key === chosen} disabled={o.text === null}
            tabIndex={o.key === chosen ? 0 : -1} title={o.text === null ? "לא נכתבה המלצה בגישה הזו למקרה הזה." : undefined}
            className={o.key === chosen ? "dial-label on" : "dial-label"} style={LABEL_POS[o.angle]}
            onClick={() => setChosen(o.key)}>
            {o.label}
          </button>
        ))}
      </div>
      <div className="recommendation" aria-live="polite" ref={recBox}>
        <div className="chips">
          <span className="chip">{current.label}</span>
          {current.key === "general" && plan.recommendation.hats.length > 0 && (
            <span className="muted small">ההמלצה הכללית משלבת את הגישות: {plan.recommendation.hats.map((h) => HAT_LABEL[h] ?? h).join(", ")}</span>
          )}
        </div>
        <p className="pre">{current.text}</p>
        <div><SourcesButton sources={current.sources} /></div>
      </div>
    </div>
  );
}
