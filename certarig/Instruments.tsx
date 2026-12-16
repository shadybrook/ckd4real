import { useEffect, useMemo, useRef, useState } from "react";
import { Activity, Cpu, Maximize, Minus, Plus, Tag } from "lucide-react";
import "./flow.css";

export type Check = {
  label: string;
  channel: string;
  low: number;
  high: number;
  start: number;
  end: number;
};
type Part = {
  ref: string;
  value: string;
  x: number;
  y: number;
  w: number;
  h: number;
  side: "front" | "back";
  role?: "series" | "shunt" | "measured" | null;
  note?: string;
};
export type ScenarioEvent = { time: number; label: string };
export type Scenario = {
  id: string;
  label: string;
  expected: "normal" | "fault" | "loss";
  samples: number[][];
  checks: (Check & { expected?: "normal" | "fault" | "loss" | null })[];
  condition?: string;
  question?: string;
  boundary?: string;
  events?: ScenarioEvent[];
};
export type Board = {
  id: string;
  name: string;
  revision: string;
  limits: string;
  hashes: Record<string, string>;
  width: number;
  height: number;
  parts: Part[];
  channels: { id: string; label: string; unit: string; refs: string[] }[];
  cases: Scenario[];
};
export type Result = Check & {
  case_id: string;
  unit: string;
  min: number;
  max: number;
  time: number;
  expected: Scenario["expected"];
  inside: boolean;
  passed: boolean;
  message: string;
};
export const fmt = (v: number) =>
  Number.isFinite(v) ? String(+v.toPrecision(5)) : "—";

function outside(check: Check, t: number, value: number) {
  return (
    t >= check.start &&
    t <= check.end &&
    (value < check.low || value > check.high)
  );
}

function FlowLink({
  a,
  b,
  size,
  blocks,
  progress,
}: {
  a: Part;
  b: Part;
  size: number;
  blocks: boolean;
  progress?: number;
}) {
  const dx = b.x - a.x,
    dy = b.y - a.y;
  const length = Math.hypot(dx, dy);
  if (!length) return null;
  // Clip at the block boundary so arrows never cross endpoint text.
  const inset = (p: Part) =>
    blocks
      ? (length * Math.min(p.w / Math.abs(dx), p.h / Math.abs(dy))) / 2
      : Math.min(size * 0.5, length * 0.14);
  const start = inset(a),
    end = length - inset(b);
  const scale = Math.min(size, (end - start) / 1.6);
  if (scale <= 0) return null;
  const span = (end - start) / scale;
  return (
    <g
      transform={`translate(${a.x} ${a.y}) rotate(${(Math.atan2(dy, dx) * 180) / Math.PI}) translate(${start} 0) scale(${scale})`}
    >
      <path d={`M0 0H${span - 0.5}`} stroke="#0b1825" strokeWidth=".56" />
      <path
        d={`M0 0H${span - 0.5}`}
        stroke="currentColor"
        strokeWidth=".24"
        strokeDasharray=".65 .26"
      />
      <path
        d={`M${span} 0l-1.15 -.65v1.3Z`}
        fill="currentColor"
        stroke="#0b1825"
        strokeWidth=".12"
      />
      {progress !== undefined && (
        <circle
          className="flow-pulse"
          transform={`translate(${span * progress} 0)`}
          r=".45"
          fill="white"
          stroke="#0b1825"
          strokeWidth=".14"
        />
      )}
    </g>
  );
}

function Footprint({
  part: p,
  active,
  selected,
  block,
  onPick,
}: {
  part: Part;
  active: boolean;
  selected: boolean;
  block: boolean;
  onPick: () => void;
}) {
  const { w, h, ref } = p;
  const caption = p.value
    .replace(/^Functional block: /, "")
    .replace(/ (effective|class|load)$/, "");
  const chip = /^(U|IC|MCU|Q)/i.test(ref);
  const connector = /^(J|P|USB|CN)/i.test(ref);
  const metal = active ? "#9cffea" : "#dbbd83";
  const font = (text: string) =>
    Math.min(h * 0.28, (w * 1.4) / (text.length + 1));
  const pins = Math.max(3, Math.min(16, Math.round(Math.max(w, h) / 0.65)));
  return (
    <g
      transform={`translate(${-w / 2} ${-h / 2})`}
      className="part"
      tabIndex={0}
      role="button"
      aria-label={`${ref} ${p.value}`}
      aria-pressed={selected}
      onClick={onPick}
      onKeyDown={(e) => {
        if (["Enter", " "].includes(e.key)) {
          e.preventDefault();
          onPick();
        }
      }}
    >
      <title>
        {ref} · {p.value}
        {!block && ` · ${p.x}, ${p.y} mm`}
      </title>
      <rect
        className="outline"
        x={-0.18}
        y={-0.18}
        width={w + 0.36}
        height={h + 0.36}
        rx=".18"
        fill={
          block
            ? active
              ? "#104440"
              : "#192e40"
            : active
              ? "#2ae4c4"
              : "#12242b"
        }
        stroke={selected ? "white" : active ? "#47ffdd" : "#789198"}
        strokeWidth={selected ? 2.4 : active ? 1.7 : 0.65}
        vectorEffect="non-scaling-stroke"
      />
      {block ? (
        <g textAnchor="middle" dominantBaseline="central">
          <text
            x={w / 2}
            y={h * 0.32}
            fontWeight="bold"
            fontSize={font(ref)}
            fill={active ? "#79ffe2" : "#fff"}
          >
            {ref}
          </text>
          <text x={w / 2} y={h * 0.68} fontSize={font(caption)} fill="#dae7ef">
            {caption}
          </text>
        </g>
      ) : chip ? (
        <>
          {Array.from({ length: pins }, (_, i) => (
            <g key={i}>
              {[0, 0.81].map((k) => (
                <g key={k}>
                  <rect
                    fill={metal}
                    x={((i + 0.24) * w) / pins}
                    y={k * h}
                    width={(w * 0.52) / pins}
                    height={h * 0.19}
                  />
                  <rect
                    fill={metal}
                    y={((i + 0.24) * h) / pins}
                    x={k * w}
                    height={(h * 0.52) / pins}
                    width={w * 0.19}
                  />
                </g>
              ))}
            </g>
          ))}
          <rect
            x={w * 0.12}
            y={h * 0.12}
            width={w * 0.76}
            height={h * 0.76}
            rx=".14"
            fill={active ? "#07574e" : "#111c25"}
            stroke="#68777e"
            strokeWidth=".05"
          />
          <circle
            cx={w * 0.22}
            cy={h * 0.22}
            r={Math.min(w, h) * 0.038}
            fill="#a7bbc0"
          />
        </>
      ) : connector ? (
        <g transform={w < h ? `translate(${w} 0) rotate(90)` : undefined}>
          {Array.from({ length: pins }, (_, i) => (
            <rect
              key={i}
              x={((i + 0.18) * Math.max(w, h)) / pins}
              y={Math.min(w, h) * 0.17}
              width={(Math.max(w, h) * 0.64) / pins}
              height={Math.min(w, h) * 0.66}
              fill={metal}
              rx=".09"
            />
          ))}
        </g>
      ) : (
        <>
          <rect width={w} height={h} fill={metal} rx=".1" />
          <rect
            x={w > h ? w * 0.21 : 0}
            y={w > h ? 0 : h * 0.21}
            width={w > h ? w * 0.58 : w}
            height={w > h ? h : h * 0.58}
            fill={
              active ? "#009e8b" : ref.startsWith("C") ? "#9f774f" : "#26333e"
            }
          />
        </>
      )}
      <rect width={w} height={h} fill="transparent" />
    </g>
  );
}

export function Schematic({
  path,
  channel,
  parts,
}: {
  path: string[];
  channel: Board["channels"][number];
  parts: Part[];
}) {
  const byRef = new Map(parts.map((part) => [part.ref, part]));
  const shunts = channel.refs.filter((ref) => byRef.get(ref)?.role === "shunt");
  if (!path.length) return null;
  const width = Math.max(280, path.length * 92);
  return (
    <svg
      className="schematic"
      viewBox={`0 0 ${width} 86`}
      role="img"
      aria-label={`Logical path ${path.join(" to ")}`}
    >
      <text x="8" y="14" fill="#5d7380" fontSize="11">
        Logical path
      </text>
      {path.map((ref, index) => {
        const x = 16 + index * 92;
        return (
          <g key={ref}>
            {index > 0 && (
              <path
                d={`M${x - 28} 40H${x - 2}`}
                stroke="#c47b2b"
                markerEnd="url(#logical-arrow)"
              />
            )}
            <rect
              x={x}
              y="26"
              width="64"
              height="28"
              rx="4"
              fill="#163244"
              stroke="#8fd9cf"
            />
            <text
              x={x + 32}
              y="44"
              textAnchor="middle"
              fill="#e8f4f2"
              fontSize="12"
            >
              {ref}
            </text>
          </g>
        );
      })}
      {shunts.map((ref) => {
        const x = 16 + (path.length - 1) * 92 + 32;
        return (
          <g key={ref}>
            <path d={`M${x} 54V70`} stroke="#c47b2b" />
            <text x={x + 8} y="74" fill="#e8f4f2" fontSize="12">
              {ref} shunt
            </text>
          </g>
        );
      })}
      <defs>
        <marker
          id="logical-arrow"
          markerWidth="8"
          markerHeight="8"
          refX="7"
          refY="4"
          orient="auto"
        >
          <path d="M0 0 8 4 0 8" fill="#c47b2b" />
        </marker>
      </defs>
    </svg>
  );
}

export function Layout({
  board: b,
  channel,
  onChannel,
  path = [],
  sample,
  running = false,
  check,
  source,
}: {
  board: Board;
  channel: Board["channels"][number];
  onChannel: (id: string) => void;
  path?: string[];
  sample?: number[];
  running?: boolean;
  check?: Check;
  source?: string;
}) {
  const [side, setSide] = useState<Part["side"]>("front");
  const [focus, setFocus] = useState<Part>();
  const [zoom, setZoom] = useState(1);
  const [labels, setLabels] = useState(true);
  const viewport = useRef<HTMLDivElement>(null);
  const linked = new Set(channel.refs);
  const blocks = b.id === "board-b";
  const col = b.channels.findIndex((c) => c.id === channel.id) + 1;
  const t = sample?.[0] ?? NaN;
  const value = col ? (sample?.[col] ?? NaN) : NaN;
  const known = Number.isFinite(t) && Number.isFinite(value);
  const off = known && channel.unit === "V" && value === 0;
  const limit = check?.channel === channel.id ? check : undefined;
  const inWindow = limit && known && t >= limit.start && t <= limit.end;
  const fault = known && limit && outside(limit, t, value);
  const status = !known
    ? running
      ? "Awaiting sample"
      : "No sample"
    : !limit
      ? "Unchecked"
      : !inWindow
        ? "Outside check time"
        : fault
          ? "Outside limits"
          : "Within limits";
  const origin =
    source === "replay"
      ? "Replay"
      : source === "simulated"
        ? "Simulated"
        : source === "spice"
          ? "SPICE"
          : source;
  const tone = fault ? "fault" : off ? "off" : known ? "sample" : "idle";
  useEffect(() => {
    const first = b.parts.find((p) => channel.refs.includes(p.ref));
    if (first)
      setSide((s) =>
        b.parts.some((p) => p.side === s && channel.refs.includes(p.ref))
          ? s
          : first.side,
      );
    setFocus((p) =>
      p && b.parts.includes(p) && channel.refs.includes(p.ref) ? p : undefined,
    );
  }, [channel, b]);
  useEffect(() => {
    const el = viewport.current!;
    el.scrollTo(
      (el.scrollWidth - el.clientWidth) / 2,
      (el.scrollHeight - el.clientHeight) / 2,
    );
  }, [zoom]);
  const parts = b.parts
    .filter((p) => blocks || p.side === side)
    .sort((a, c) => c.w * c.h - a.w * a.h);
  const { width: w, height: h } = b;
  const size = Math.min(w, h) / 35;
  const x = (p: Part) => (!blocks && side === "back" ? w - p.x : p.x);
  const visible = new Map(parts.map((p) => [p.ref, { ...p, x: x(p) }]));
  const hidden = [...new Set([...path, ...linked])].filter(
    (ref) => !visible.has(ref),
  );
  // A logical sweep, not a propagation delay. No clock runs between samples.
  const period = limit && limit.end > 0 ? limit.end : 1000;
  const progress =
    running && known && !off ? Math.max(0, t / period) % 1 : undefined;
  const links = (
    <g className="flow-links" pointerEvents="none" aria-hidden="true">
      {path.slice(1).map((ref, i) => {
        const a = visible.get(path[i]),
          b = visible.get(ref);
        return (
          a &&
          b && (
            <FlowLink
              key={i}
              a={a}
              b={b}
              size={size}
              blocks={blocks}
              progress={progress}
            />
          )
        );
      })}
    </g>
  );
  function pick(p: Part) {
    if (!linked.has(p.ref)) {
      const ch = b.channels.find((c) => c.refs.includes(p.ref));
      if (ch) onChannel(ch.id);
    }
    setFocus(p);
  }
  const placed: { x: number; y: number; r: number }[] = [];
  const captions = [...parts]
    .sort((a, c) => Number(linked.has(c.ref)) - Number(linked.has(a.ref)))
    .map((p) => {
      const r = (p.ref.length * 0.33 + 0.2) * size;
      const cy =
        p.h > size * 2 && p.w > r * 2 ? p.y : p.y - p.h / 2 - size * 0.83;
      if (
        placed.some(
          (l) =>
            Math.abs(l.y - cy) < size * 1.08 && Math.abs(l.x - x(p)) < r + l.r,
        )
      )
        return null;
      placed.push({ x: x(p), y: cy, r });
      return (
        <text
          key={p.ref}
          x={x(p)}
          y={cy}
          fontSize={size}
          textAnchor="middle"
          dominantBaseline="central"
          fill={linked.has(p.ref) ? "#79ffe2" : "#d6e4e6"}
          stroke="#122931"
          strokeWidth={size * 0.25}
          paintOrder="stroke"
        >
          {p.ref}
        </text>
      );
    });
  return (
    <section className="layout flow-layout" data-tone={tone}>
      <div className="bar">
        <h2>
          <Cpu /> {blocks ? "Functional blocks" : "Board layout"}
        </h2>
        {blocks ? (
          <span className="flow-note">No CAD</span>
        ) : (
          <>
            <div className="seg">
              {(["front", "back"] as const).map((s) => (
                <button
                  key={s}
                  aria-pressed={s === side}
                  onClick={() => {
                    setSide(s);
                    setFocus(undefined);
                  }}
                >
                  {s === "front" ? "Front" : "Back"}
                </button>
              ))}
            </div>
            <button
              className="icon"
              aria-label="Part labels"
              aria-pressed={labels}
              title="Part labels"
              onClick={() => setLabels(!labels)}
            >
              <Tag />
            </button>
          </>
        )}
      </div>
      <div className="stage">
        <div ref={viewport} className="viewport">
          <svg
            style={{ width: `${100 * zoom}%`, height: `${100 * zoom}%` }}
            viewBox={`${-size * 3} ${-size * 3} ${w + 6 * size} ${h + 6 * size}`}
            aria-label={
              blocks
                ? "Functional block diagram, not physical placement"
                : `${side} component placement in millimeters`
            }
          >
            {!blocks && (
              <>
                <defs>
                  <pattern
                    id="mesh"
                    width={size * 3}
                    height={size * 3}
                    patternUnits="userSpaceOnUse"
                  >
                    <path
                      d={`M0 ${3 * size}V0H${3 * size}`}
                      fill="none"
                      stroke="#446765"
                      strokeWidth={size * 0.045}
                    />
                    <circle r={size * 0.11} fill="#598383" />
                  </pattern>
                </defs>
                <rect
                  width={w}
                  height={h}
                  rx={size}
                  fill="#194240"
                  stroke="#75aaa1"
                  strokeWidth={size * 0.14}
                />
                <rect width={w} height={h} rx={size} fill="url(#mesh)" />
                <rect
                  x={size * 0.48}
                  y={size * 0.48}
                  width={w - size * 0.96}
                  height={h - size * 0.96}
                  rx={size * 0.65}
                  fill="none"
                  stroke="#62938e"
                  strokeWidth={size * 0.045}
                />
              </>
            )}
            {blocks && links}
            {parts
              .filter((p) => linked.has(p.ref))
              .map((p) => (
                <rect
                  className="flow-probe"
                  pointerEvents="none"
                  key={p.ref}
                  x={x(p) - p.w / 2 - size * 0.57}
                  y={p.y - p.h / 2 - size * 0.57}
                  width={p.w + size * 1.14}
                  height={p.h + size * 1.14}
                  rx={size * 0.41}
                  fill="#2effcb"
                  fillOpacity=".23"
                  stroke="#4dfadd"
                  strokeWidth={size * 0.09}
                />
              ))}
            {parts.map((p) => (
              <g key={p.ref} transform={`translate(${x(p)} ${p.y})`}>
                <Footprint
                  part={p}
                  block={blocks}
                  selected={p === focus}
                  active={linked.has(p.ref)}
                  onPick={() => pick(p)}
                />
              </g>
            ))}
            {!blocks && links}
            {!blocks && labels && <g pointerEvents="none">{captions}</g>}
            {!parts.length && (
              <text
                x={w / 2}
                y={h / 2}
                textAnchor="middle"
                fontSize={size * 1.4}
                fill="white"
              >
                No parts on this side
              </text>
            )}
          </svg>
        </div>
        {!blocks && (
          <span className="dimensions">
            {w} × {h} mm
          </span>
        )}
        <div className="zoom">
          <button
            aria-label="Zoom in"
            disabled={zoom >= 4}
            onClick={() => setZoom(zoom + 0.5)}
          >
            <Plus />
          </button>
          <button
            aria-label="Zoom out"
            disabled={zoom <= 1}
            onClick={() => setZoom(zoom - 0.5)}
          >
            <Minus />
          </button>
          <button aria-label="Fit board" onClick={() => setZoom(1)}>
            <Maximize />
          </button>
        </div>
        <div className="readout">
          {focus ? (
            <>
              <strong>{focus.ref}</strong> · {focus.role ?? focus.value}
              {!linked.has(focus.ref) && " · Unmapped"}
            </>
          ) : (
            <>
              <i />
              {channel.label} · {parts.filter((p) => linked.has(p.ref)).length}{" "}
              highlighted
            </>
          )}
        </div>
      </div>
      <Schematic path={path} channel={channel} parts={b.parts} />
      <div className="flow-panel">
        <div className="flow-reading">
          <span>
            {origin ?? "Sample"} · {channel.label}
          </span>
          <strong>
            {known
              ? `${fmt(value)} ${channel.unit}${off ? " · Off" : ""}`
              : "—"}
          </strong>
          {known && <span>{fmt(t)} ms</span>}
          <span role="status">{status}</span>
        </div>
        {focus?.note && <p>{focus.note}</p>}
        {path.length > 0 && (
          <div className="flow-route">
            Logical path <b>{path.join(" → ")}</b>
          </div>
        )}
        {hidden.length > 0 && (
          <div className="flow-hidden">
            Hidden:{" "}
            {hidden
              .map(
                (ref) =>
                  `${ref} (${b.parts.find((p) => p.ref === ref)?.side ?? "unplaced"})`,
              )
              .join(", ")}
          </div>
        )}
      </div>
    </section>
  );
}

export function Trace({
  rows,
  scenario,
  check,
  board,
  mode,
}: {
  rows: number[][];
  scenario: Scenario;
  check: Check;
  board: Board;
  mode: string;
}) {
  const holder = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(800);
  const [cursor, setCursor] = useState<number>();
  useEffect(() => {
    const observer = new ResizeObserver(([e]) =>
      setWidth(Math.max(240, e.contentRect.width)),
    );
    observer.observe(holder.current!);
    return () => observer.disconnect();
  }, []);
  const col = board.channels.findIndex((c) => c.id === check.channel) + 1;
  const channel = board.channels[col - 1];
  const left = 58,
    right = width - 22,
    top = 16,
    bottom = 162;
  const from = Math.min(scenario.samples[0][0], check.start);
  const to = Math.max(
    scenario.samples[scenario.samples.length - 1][0],
    check.end,
  );
  let min = check.low,
    max = check.high;
  for (const row of rows) {
    min = Math.min(min, row[col]);
    max = Math.max(max, row[col]);
  }
  const pad = (max - min || 1) * 0.19;
  const x = (v: number) =>
    left + ((right - left) * (v - from)) / (to - from || 1);
  const y = (v: number) =>
    bottom - ((bottom - top) * (v - min + pad)) / (max - min + pad * 2);
  const fault = (row: number[]) => outside(check, row[0], row[col]);
  const latest = rows.at(-1);
  const point = (row: number[]) => `${x(row[0])},${y(row[col])}`;
  const paths = useMemo(() => {
    const trace: string[] = [],
      faults: string[] = [],
      markers: string[] = [];
    rows.forEach((row, i) => {
      const p = point(row);
      trace.push(p);
      if (!fault(row)) return;
      const begins = i === 0 || !fault(rows[i - 1]);
      faults.push((begins ? "M" : "L") + p);
      if (begins || i === rows.length - 1 || !fault(rows[i + 1]))
        markers.push(`M${p}h.01`);
    });
    return {
      trace: trace.join(" "),
      faults: faults.join(""),
      markers: markers.join(""),
    };
  }, [rows, check, col, width, from, to]);
  const nearest =
    cursor === undefined
      ? undefined
      : rows.reduce<number[] | undefined>(
          (a, r) =>
            !a || Math.abs(x(r[0]) - cursor) < Math.abs(x(a[0]) - cursor)
              ? r
              : a,
          undefined,
        );
  const ticks = width < 500 ? 4 : 8;
  return (
    <section className="trace">
      <div className="bar">
        <h2>
          <Activity /> {channel.label}
        </h2>
        <span className="badge">{mode}</span>
        {latest && (
          <span className="flow-time">
            Latest · {fmt(latest[0])} ms · {fmt(latest[col])} {channel.unit}
          </span>
        )}
        <div className="legend">
          <span>
            Limits {fmt(check.low)}–{fmt(check.high)} {channel.unit}
          </span>
          <span>Outside limits</span>
        </div>
      </div>
      <div ref={holder} className="plot">
        <svg
          viewBox={`0 0 ${width} 200`}
          role="img"
          aria-label={`${channel.label} in ${channel.unit} over time, ${rows.length} samples`}
          onPointerMove={(e) =>
            setCursor(e.clientX - e.currentTarget.getBoundingClientRect().left)
          }
          onPointerLeave={() => setCursor(undefined)}
        >
          {Array.from({ length: ticks + 1 }, (_, i) => {
            const t = from + ((to - from) * i) / ticks;
            return (
              <g key={i}>
                <path d={`M${x(t)} ${top}V${bottom}`} stroke="#e6ebee" />
                <text x={x(t)} y="182" textAnchor="middle">
                  {fmt(t)} ms
                </text>
              </g>
            );
          })}
          {(scenario.events ?? []).map((event) => (
            <g key={event.label}>
              <path
                d={`M${x(event.time)} ${top}V${bottom}`}
                stroke="#c47b2b"
                strokeDasharray="3 3"
              />
              <text x={x(event.time)} y="12" textAnchor="middle" fontSize="10">
                {event.label}
              </text>
            </g>
          ))}
          {Array.from({ length: 5 }, (_, i) => {
            const v = min + ((max - min) * i) / 4;
            return (
              <g key={i}>
                <path d={`M${left} ${y(v)}H${right}`} stroke="#e6ebee" />
                <text x={left - 9} y={y(v) + 4} textAnchor="end">
                  {fmt(v)}
                </text>
              </g>
            );
          })}
          <text x="8" y="13">
            {channel.unit}
          </text>
          <text x={(left + right) / 2} y="197" textAnchor="middle">
            Time (ms)
          </text>
          <rect
            x={x(check.start)}
            y={y(check.high)}
            width={x(check.end) - x(check.start)}
            height={y(check.low) - y(check.high)}
            fill="#079785"
            opacity=".08"
          />
          {[check.low, check.high].map((v, i) => (
            <path
              key={i}
              d={`M${x(check.start)} ${y(v)}H${x(check.end)}`}
              stroke="#379889"
              strokeDasharray="5 4"
            />
          ))}
          <polyline
            points={paths.trace}
            stroke="#087b71"
            strokeWidth="2.2"
            fill="none"
          />
          <path
            d={paths.faults}
            stroke="#db532e"
            strokeWidth="2.6"
            fill="none"
          />
          <path
            d={paths.markers}
            stroke="#db532e"
            strokeWidth="6"
            strokeLinecap="round"
            fill="none"
          />
          {latest && (
            <g
              transform={`translate(${x(latest[0])} ${y(latest[col])})`}
              color={fault(latest) ? "#db532e" : "#087b71"}
              pointerEvents="none"
            >
              <path
                d={`M0 ${top - y(latest[col])}V${bottom - y(latest[col])}`}
                stroke="currentColor"
                strokeDasharray="3 3"
                opacity=".6"
              />
              <circle
                r="5"
                stroke="white"
                strokeWidth="2"
                fill="currentColor"
              />
            </g>
          )}
          {!rows.length && (
            <text x={(left + right) / 2} y="90" textAnchor="middle">
              Waiting for samples…
            </text>
          )}
          {nearest && (
            <g>
              <path d={`M${x(nearest[0])} ${top}V${bottom}`} stroke="#61717d" />
              <circle
                cx={x(nearest[0])}
                cy={y(nearest[col])}
                r="4"
                fill={fault(nearest) ? "#db532e" : "#087b71"}
              />
            </g>
          )}
        </svg>
        {nearest && (
          <output
            style={{
              left: Math.max(0, Math.min(width - 165, x(nearest[0]) + 8)),
            }}
          >
            {fmt(nearest[0])} ms · {fmt(nearest[col])} {channel.unit}
          </output>
        )}
      </div>
    </section>
  );
}
