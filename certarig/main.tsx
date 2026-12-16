import { useEffect, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  AlertCircle,
  Cable,
  CheckCircle2,
  ChevronDown,
  CircleX,
  Download,
  History,
  Info,
  ListChecks,
  Play,
  Plus,
  RotateCcw,
  Square,
  Upload,
  X,
} from "lucide-react";
import {
  Layout,
  Trace,
  fmt,
  type Board,
  type Check,
  type Result,
} from "./Instruments";
import "./style.css";

type Run = {
  id: string;
  board: string;
  created: string;
  status: "running" | "completed" | "interrupted" | "cancelled";
  source: "replay" | "simulated" | "spice";
  solves?: Record<string, { samples: number; stop_ms: number }>;
  results: Result[];
  error: string;
};
type Item = {
  case_id: string;
  check: Check;
  index: number | null;
  expected: Result["expected"];
};
type Plan = {
  board: string;
  source: Run["source"];
  case_id: string | null;
  index: number | null;
  check: Check | null;
};
const suite = (b: Board): Item[] =>
  b.cases.flatMap((c) =>
    c.checks.map((check, index) => ({
      case_id: c.id,
      expected: check.expected ?? c.expected,
      check,
      index,
    })),
  );
const signature = (c: Check) =>
  JSON.stringify([c.channel, c.low, c.high, c.start, c.end]);
const plain = ({ label, channel, low, high, start, end }: Check) => ({
  label,
  channel,
  low,
  high,
  start,
  end,
});
const stamp = (run: Run) => new Date(run.created).toLocaleString();
const sourceLabel = (s: Run["source"]) =>
  s === "spice" ? "ngspice" : s === "replay" ? "Replay" : "Simulated";
type Paths = Record<string, Record<string, string[]>>;
type Traces = Record<string, number[][]>;
const boardName = (b: Board) => (b.id === "revc" ? "Board A · Rev C" : b.name);
const path = (id: string) => `/api/runs/${encodeURIComponent(id)}`;
const resultKey = (r: Result) =>
  JSON.stringify([r.case_id, r.expected, r.unit, signature(r)]);
function compatible(a: Run, b: Run, boards: Board[]) {
  const profile = (r: Run) => {
    const board = boards.find((p) => p.id === r.board);
    return (
      board &&
      JSON.stringify([
        board.name,
        board.channels.map((c) => [c.id, c.unit]).sort(),
        r.results.map(resultKey).sort(),
      ])
    );
  };
  return (
    a.id !== b.id &&
    a.status === "completed" &&
    b.status === "completed" &&
    !!profile(a) &&
    profile(a) === profile(b)
  );
}

async function api<T>(url: string, body?: unknown): Promise<T> {
  const response = await fetch(
    url,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok) {
    const d = data.detail;
    throw Error(
      Array.isArray(d)
        ? d
            .map((e) =>
              typeof e === "string" ? e : `${e.loc?.join(".")}: ${e.msg}`,
            )
            .join("; ")
        : d || response.statusText,
    );
  }
  return data;
}

function Dialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} aria-label={title} onCancel={close}>
      <div className="bar">
        <h2>{title}</h2>
        <button className="icon" aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      <div className="content">{children}</div>
    </dialog>
  );
}

function Custom({
  board,
  fresh,
  item,
  save,
}: {
  board: Board;
  fresh: boolean;
  item: Item;
  save: (item: Item) => void;
}) {
  const [caseId, setCase] = useState(item.case_id);
  const [channel, setChannel] = useState(item.check.channel);
  const [error, setError] = useState("");
  const c = board.cases.find((s) => s.id === caseId)!;
  const unit = board.channels.find((ch) => ch.id === channel)!.unit;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        const check = {
          channel,
          label: String(f.get("label")).trim(),
          low: Number(f.get("low")),
          high: Number(f.get("high")),
          start: Number(f.get("start")),
          end: Number(f.get("end")),
        };
        if (!check.label) return setError("Enter a test name.");
        if (check.low >= check.high)
          return setError("Lower limit must be below the upper limit.");
        if (check.start > check.end)
          return setError("Start must not be after end.");
        if (
          !fresh &&
          !c.samples.some((r) => r[0] >= check.start && r[0] <= check.end)
        )
          return setError(
            "Choose a time window containing at least one sample.",
          );
        save({ check, case_id: caseId, index: null, expected: "normal" });
      }}
    >
      <p>
        Custom tests expect all samples to stay inside the limits. Run this test
        separately from the board suite.
      </p>
      <label>
        Test name
        <input
          required
          name="label"
          maxLength={200}
          defaultValue={item.index === null ? item.check.label : "Custom test"}
        />
      </label>
      <label>
        Recording
        <select value={caseId} onChange={(e) => setCase(e.target.value)}>
          {board.cases.map((s) => (
            <option key={s.id} value={s.id}>
              {s.label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Channel
        <select value={channel} onChange={(e) => setChannel(e.target.value)}>
          {board.channels.map((ch) => (
            <option key={ch.id} value={ch.id}>
              {ch.label} ({ch.unit})
            </option>
          ))}
        </select>
      </label>
      <div className="fields">
        {(["low", "high", "start", "end"] as const).map((k) => {
          const limit = k === "low" || k === "high";
          const start = c.samples[0][0],
            end = c.samples[c.samples.length - 1][0];
          return (
            <label key={k + caseId}>
              {
                {
                  low: "Lower limit",
                  high: "Upper limit",
                  start: "Start",
                  end: "End",
                }[k]
              }{" "}
              ({limit ? unit : "ms"})
              <input
                required
                type="number"
                name={k}
                step="any"
                min={limit ? undefined : start}
                max={limit ? undefined : end}
                defaultValue={
                  limit || caseId === item.case_id
                    ? item.check[k]
                    : k === "start"
                      ? start
                      : end
                }
              />
            </label>
          );
        })}
      </div>
      <p>
        Recording: {c.samples[0][0]}–{c.samples[c.samples.length - 1][0]} ms ·
        Both endpoints included
      </p>
      {error && <p role="alert">{error}</p>}
      <button className="primary">Preview test</button>
    </form>
  );
}

function App() {
  const [boards, setBoards] = useState<Board[]>([]);
  const [id, setId] = useState("");
  const [runs, setRuns] = useState<Run[]>([]);
  const [run, setRun] = useState<Run>();
  const [baseline, setBaseline] = useState("");
  const [custom, setCustom] = useState<Item>();
  const [selected, select] = useState(0);
  const [source, setSource] = useState<Run["source"]>("spice");
  const [paths, setPaths] = useState<Paths>({});
  const [traces, setTraces] = useState<Traces>({});
  const [solving, setSolving] = useState(false);
  const [modal, setModal] = useState<"history" | "custom" | "info">();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState(false);
  const [connection, setConnection] = useState<
    "offline" | "connecting" | "online"
  >("offline");
  const [plan, setPlan] = useState<Plan>();
  const [stream, setStream] = useState<{ id: string; rows: number[][] }>();
  const socket = useRef<WebSocket | null>(null);
  const pending = useRef<Plan | null>(null);
  const file = useRef<HTMLInputElement>(null);
  const board = boards.find((b) => b.id === id);
  const busy = !!plan;
  const locked = busy || working || connection === "connecting";
  const fail = (e: unknown) =>
    setError(e instanceof Error ? e.message : String(e));
  function reset(boardId: string) {
    if (id !== boardId) {
      disconnect();
      setSource(paths[boardId] ? "spice" : "replay");
    }
    setTraces({});
    setId(boardId);
    select(0);
    setRun(undefined);
    setCustom(undefined);
    setBaseline("");
    setStream(undefined);
    setError("");
  }
  async function refresh() {
    try {
      setRuns(await api<Run[]>("/api/runs"));
    } catch (e) {
      fail(e);
    }
  }
  useEffect(() => {
    Promise.all([api<Board[]>("/api/boards"), api<Paths>("/api/paths")])
      .then(([bs, routes]) => {
        setPaths(routes);
        setSource(routes[bs[0]?.id] ? "spice" : "replay");
        setBoards(bs);
        setId(bs[0]?.id ?? "");
      })
      .catch(fail)
      .finally(() => setLoading(false));
    void refresh();
    return () => socket.current?.close();
  }, []);
  async function importBoard(f: File) {
    setWorking(true);
    try {
      if (f.size > 8 * 1024 * 1024) throw Error("Profile exceeds 8 MiB.");
      const b = await api<Board>("/api/boards", JSON.parse(await f.text()));
      setBoards((bs) => [...bs.filter((p) => p.id !== b.id), b]);
      reset(b.id);
    } catch (e) {
      fail(e);
    } finally {
      setWorking(false);
    }
  }
  async function load(r: Run) {
    setWorking(true);
    setModal(undefined);
    try {
      const saved = await api<Run>(path(r.id) + ".json");
      if (!boards.some((b) => b.id === saved.board))
        throw Error(
          "Board profile unavailable. Import it before opening this report.",
        );
      const samples =
        saved.source === "spice"
          ? await api<Traces>(`/api/trace/${saved.id}`)
          : {};
      reset(saved.board);
      setTraces(samples);
      setRun(saved);
    } catch (e) {
      fail(e);
    } finally {
      setWorking(false);
    }
  }
  function finish() {
    setSolving(false);
    pending.current = null;
    setPlan(undefined);
    setStream(undefined);
  }
  function connect() {
    setError("");
    const ws = new WebSocket(
      `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/stream`,
    );
    socket.current = ws;
    setConnection("connecting");
    ws.onopen = () => {
      setConnection("online");
      if (pending.current) ws.send(JSON.stringify(pending.current));
    };
    ws.onmessage = (e) => {
      if (socket.current !== ws) return;
      const msg = JSON.parse(e.data);
      if (msg.type === "solving") {
        setSolving(true);
        setStream(undefined);
      }
      if (msg.type === "error") {
        setError(msg.message);
        finish();
        setRun(undefined);
        return;
      }
      if (msg.type === "samples") {
        setSolving(false);
        if (pending.current?.source === "spice") {
          setTraces((prev) => ({
            ...prev,
            [msg.case_id]: msg.reset
              ? msg.rows
              : (prev[msg.case_id] ?? []).concat(msg.rows),
          }));
        }
        setStream((prev) => ({
          id: msg.case_id,
          rows:
            !msg.reset && prev && prev.id === msg.case_id
              ? prev.rows.concat(msg.rows)
              : msg.rows,
        }));
      }
      if (msg.type === "run") {
        const next: Run = msg.run;
        if (next.source === "spice" && next.status === "running")
          setStream(undefined);
        setRun(next);
        if (next.status !== "running") {
          finish();
          setRuns((rs) => [next, ...rs.filter((r) => r.id !== next.id)]);
        }
      }
    };
    ws.onclose = (e) => {
      if (socket.current !== ws) return;
      socket.current = null;
      setConnection("offline");
      if (pending.current) {
        finish();
        setRun(
          (prev) =>
            prev && {
              ...prev,
              status: "interrupted",
              error:
                "Stream disconnected. Reload history for the saved report.",
            },
        );
        setError("Stream closed before the run finished.");
      } else if (e.code !== 1000)
        setError("Connection lost. Reconnect to continue.");
    };
  }
  function disconnect() {
    socket.current?.close(1000);
    if (!pending.current) {
      socket.current = null;
      setConnection("offline");
    }
  }
  function start(single?: Item) {
    setTraces({});
    setSolving(source === "spice");
    const request: Plan = {
      board: id,
      source,
      case_id: single?.case_id ?? null,
      index: single?.index ?? null,
      check: single?.index === null ? plain(single.check) : null,
    };
    setError("");
    setBaseline("");
    setRun(undefined);
    setStream(undefined);
    setPlan(request);
    pending.current = request;
    setCustom(single?.index === null ? single : undefined);
    select(single?.index === null ? suite(board!).length : 0);
    if (socket.current?.readyState === WebSocket.OPEN)
      socket.current.send(JSON.stringify(request));
    else connect();
  }
  const all = board ? suite(board) : [];
  const items = custom ? [...all, custom] : all;
  const resultMap = new Map<number, Result>();
  for (const r of run?.results ?? []) {
    let i = items.findIndex(
      (it, j) =>
        !resultMap.has(j) &&
        it.case_id === r.case_id &&
        it.expected === r.expected &&
        it.check.label === r.label &&
        signature(it.check) === signature(r),
    );
    if (i < 0)
      i =
        items.push({
          case_id: r.case_id,
          check: plain(r),
          index: null,
          expected: r.expected,
        }) - 1;
    resultMap.set(i, r);
  }
  const firstResult = resultMap.keys().next().value;
  const active = busy
    ? plan.case_id
      ? items.findIndex(
          (it) => it.case_id === plan.case_id && it.index === plan.index,
        )
      : Math.min(resultMap.size, items.length - 1)
    : selected;
  const position = active < 0 ? 0 : active;
  const item = items[position];
  const result = resultMap.get(position);
  const scenario = board?.cases.find((s) => s.id === item?.case_id);
  const channel = board?.channels.find((c) => c.id === item?.check.channel);
  const others = run ? runs.filter((r) => compatible(run, r, boards)) : [];
  const comparison = others.find((r) => r.id === baseline);
  const previous =
    result &&
    comparison?.results.find((r) => resultKey(r) === resultKey(result));
  const ready = !locked && (source !== "simulated" || connection === "online");
  const live = stream?.id === scenario?.id ? stream?.rows : undefined;
  const rows = busy
    ? (live ?? [])
    : result && run?.source === "spice"
      ? (traces[item.case_id] ?? [])
      : (scenario?.samples ?? []);
  const count = run?.results.length ?? 0;
  useEffect(() => {
    if (!busy && firstResult !== undefined) select(firstResult);
  }, [run?.id, busy, firstResult]);
  useEffect(() => {
    const row = document.querySelector<HTMLElement>(".test.current");
    const list = row?.parentElement;
    if (!row || !list) return;
    const offset =
      row.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (offset < 0) list.scrollTop += offset;
    else if (offset + row.offsetHeight > list.clientHeight)
      list.scrollTop += offset + row.offsetHeight - list.clientHeight;
  }, [position]);
  function chooseChannel(ch: string) {
    if (busy || !board || !scenario) return;
    let index = items.findIndex(
      (t) => t.check.channel === ch && t.case_id === item.case_id,
    );
    if (index < 0) index = items.findIndex((t) => t.check.channel === ch);
    if (index >= 0) {
      select(index);
      return;
    }
    const col = board.channels.findIndex((c) => c.id === ch) + 1;
    const [low, high] = scenario.samples.reduce(
      ([a, b], r) => [Math.min(a, r[col]), Math.max(b, r[col])],
      [Infinity, -Infinity],
    );
    const margin = (high - low || 1) * 0.05;
    setRun(undefined);
    setCustom({
      case_id: scenario.id,
      index: null,
      expected: "normal",
      check: {
        ...item.check,
        label: "Custom test",
        channel: ch,
        low: low - margin,
        high: high + margin,
      },
    });
    select(all.length);
    setModal("custom");
  }
  return (
    <>
      <header>
        <div className="shell">
          <div className="brand">
            <svg
              width="32"
              height="32"
              viewBox="0 0 32 32"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M26 8 16 2 4 9v14l12 7 10-6M21 12l-5-3-6 3.5v7L16 23l5-3"
                stroke="currentColor"
                strokeWidth="3"
                strokeLinejoin="round"
              />
              <path d="M15 16h12" stroke="currentColor" strokeWidth="3" />
              <circle cx="27" cy="16" r="3.3" fill="currentColor" />
            </svg>
            CertaRig
          </div>
          <span className="workspace">Test workspace</span>
          <button
            disabled={locked}
            onClick={() => {
              void refresh();
              setModal("history");
            }}
          >
            <History />
            Run history
          </button>
          <button
            disabled={locked || loading}
            onClick={() => file.current?.click()}
          >
            <Upload />
            Import board
          </button>
          <input
            ref={file}
            hidden
            type="file"
            accept=".json,application/json"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void importBoard(f);
              e.target.value = "";
            }}
          />
        </div>
      </header>
      <main className="shell">
        {error && (
          <div role="alert">
            <AlertCircle />
            {error}
            <button
              className="icon"
              onClick={() => setError("")}
              aria-label="Dismiss"
            >
              <X />
            </button>
          </div>
        )}
        {!board && (
          <p>
            {loading
              ? "Loading boards…"
              : "Import a board profile (.json) to begin."}
          </p>
        )}
        {board && item && scenario && channel && (
          <>
            <div className="toolbar">
              <div className="identity">
                <div className="title">
                  <h1>{boardName(board)}</h1>
                  <span>{board.revision}</span>
                  <ChevronDown />
                  <select
                    aria-label="Board revision"
                    value={id}
                    disabled={locked}
                    onChange={(e) => reset(e.target.value)}
                  >
                    {boards.map((b) => (
                      <option key={b.id} value={b.id}>
                        {boardName(b)} · {b.revision}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="meta">
                  {board.parts.length}{" "}
                  {id === "board-b" ? "model blocks" : "parts"} ·{" "}
                  {board.channels.length} channels · {board.cases.length}{" "}
                  scenarios
                  <button className="link" onClick={() => setModal("info")}>
                    <Info />
                    Profile
                  </button>
                </div>
              </div>
              <div className="sources">
                <select
                  aria-label="Test source"
                  value={source}
                  disabled={locked}
                  onChange={(e) => {
                    disconnect();
                    setSource(e.target.value as Run["source"]);
                  }}
                >
                  {paths[id] && <option value="spice">Fresh ngspice</option>}
                  <option value="replay">Replay</option>
                  <option value="simulated">Simulated device</option>
                </select>
                {source === "simulated" && (
                  <button
                    disabled={connection === "connecting"}
                    onClick={() =>
                      connection === "online" ? disconnect() : connect()
                    }
                  >
                    <Cable />
                    {connection === "online"
                      ? "Disconnect"
                      : connection === "connecting"
                        ? "Connecting…"
                        : "Connect"}
                  </button>
                )}
                {busy ? (
                  <button
                    className="stop"
                    onClick={() =>
                      socket.current?.readyState === 1
                        ? socket.current.send('{"cancel":true}')
                        : disconnect()
                    }
                  >
                    <Square />
                    Stop run
                  </button>
                ) : (
                  <button
                    className="primary"
                    disabled={!ready}
                    onClick={() => start()}
                  >
                    <Play fill="currentColor" />
                    Run suite
                  </button>
                )}
              </div>
            </div>
            {source === "spice" && !busy && (
              <p className="sim">
                Fresh circuit simulation ·{" "}
                {id === "board-b"
                  ? "1S concept model, no PCB layout"
                  : "Behavioral power model"}{" "}
                · No physical hardware
              </p>
            )}
            {source === "simulated" && (
              <p className="sim">
                Simulated device · {connection} · No physical hardware connected
              </p>
            )}
            {busy && (
              <div className="progress" role="status">
                {source === "spice"
                  ? solving
                    ? "Solving in ngspice"
                    : "Playing solved trace"
                  : sourceLabel(source)}{" "}
                · {count} / {plan.case_id ? 1 : all.length} checks{" "}
                <progress max={plan.case_id ? 1 : all.length} value={count} />
              </div>
            )}
            {run && !busy && (
              <section className="report">
                <div className="bar">
                  <strong>
                    {sourceLabel(run.source)} · {run.status}
                  </strong>
                  <span>
                    {stamp(run)} · {run.results.filter((r) => r.passed).length}/
                    {count} expectations met
                    {run.results.some((r) => !r.inside) &&
                      ` · ${run.results.filter((r) => !r.inside).length} outside limits`}
                    {run.solves &&
                      ` · ${Object.values(run.solves)
                        .reduce((n, s) => n + s.samples, 0)
                        .toLocaleString()} solver samples`}
                  </span>
                  <button className="link" onClick={() => reset(id)}>
                    <RotateCcw />
                    Preview
                  </button>
                  {(["json", "csv"] as const).map((ext) => (
                    <a key={ext} download href={`${path(run.id)}.${ext}`}>
                      <Download />
                      {ext.toUpperCase()}
                    </a>
                  ))}
                  <a
                    href={`${path(run.id)}.html`}
                    target="_blank"
                    rel="noreferrer"
                  >
                    Explanation
                  </a>
                </div>
                {run.error && <p role="alert">{run.error}</p>}
                {run.status === "completed" && (
                  <select
                    aria-label="Compare run"
                    value={baseline}
                    disabled={!others.length}
                    onChange={(e) => setBaseline(e.target.value)}
                  >
                    <option value="">
                      {others.length
                        ? "Compare with another run"
                        : "No compatible runs"}
                    </option>
                    {others.map((r) => (
                      <option key={r.id} value={r.id}>
                        {boards.find((b) => b.id === r.board)?.revision} ·{" "}
                        {stamp(r)} · {sourceLabel(r.source)}
                      </option>
                    ))}
                  </select>
                )}
              </section>
            )}
            {(scenario.condition || scenario.question || scenario.boundary) && (
              <section className="scenario" aria-label="Scenario explanation">
                <h2>{scenario.label}</h2>
                {scenario.condition && (
                  <p>
                    <b>Condition. </b>
                    {scenario.condition}
                  </p>
                )}
                {scenario.question && (
                  <p>
                    <b>Question. </b>
                    {scenario.question}
                  </p>
                )}
                {scenario.boundary && (
                  <p>
                    <b>A pass does not prove. </b>
                    {scenario.boundary}
                  </p>
                )}
              </section>
            )}
            {busy && source === "spice" && (
              <div className="rail-strip">
                <strong>{scenario.label}</strong>
                {board.channels.map((rail, i) => {
                  const sample = live?.at(-1);
                  const test = scenario.checks.find(
                    (c) => c.channel === rail.id,
                  );
                  const bounds = rail.id === channel.id ? item.check : test;
                  const checked =
                    sample &&
                    bounds &&
                    sample[0] >= bounds.start &&
                    sample[0] <= bounds.end;
                  const outside =
                    checked &&
                    (sample[i + 1] < bounds.low || sample[i + 1] > bounds.high);
                  return (
                    <span key={rail.id} data-current={channel.id === rail.id}>
                      {rail.label}{" "}
                      <b className={outside ? "fail" : checked ? "pass" : ""}>
                        {sample ? `${fmt(sample[i + 1])} ${rail.unit}` : "—"}
                        {outside ? " !" : ""}
                      </b>
                    </span>
                  );
                })}
              </div>
            )}
            <div className="grid">
              <Layout
                key={id}
                board={board}
                channel={channel}
                path={paths[id]?.[channel.id]}
                running={busy && !!live?.length}
                sample={
                  busy
                    ? live?.at(-1)
                    : result
                      ? rows.find((row) => row[0] === result.time)
                      : undefined
                }
                check={item.check}
                source={
                  result && run && !busy
                    ? `${sourceLabel(run.source)} · worst`
                    : source
                }
                onChannel={chooseChannel}
              />
              <section className="timeline">
                <div className="bar">
                  <h2>
                    <ListChecks />
                    Test sequence <small>{items.length}</small>
                  </h2>
                  <button
                    className="link"
                    disabled={locked}
                    onClick={() => setModal("custom")}
                  >
                    <Plus />
                    Custom test
                  </button>
                </div>
                <div className="tests">
                  {items.map((it, i) => {
                    const r = resultMap.get(i);
                    const c = board.cases.find((s) => s.id === it.case_id)!;
                    return (
                      <button
                        key={i}
                        disabled={busy}
                        className={`test ${i === position ? "current" : ""}`}
                        aria-pressed={position === i}
                        onClick={() => select(i)}
                      >
                        <span className="num">
                          {r ? (
                            r.passed ? (
                              <CheckCircle2 className="pass" />
                            ) : (
                              <CircleX className="fail" />
                            )
                          ) : (
                            String(i + 1).padStart(2, "0")
                          )}
                        </span>
                        <span className="summary">
                          <strong>{it.check.label}</strong>
                          <small>
                            {c.label} · {fmt(it.check.start)}–
                            {fmt(it.check.end)} ms
                          </small>
                        </span>
                        <span
                          className={`status ${r ? (r.passed ? "pass" : "fail") : it.expected}`}
                        >
                          {r
                            ? r.passed
                              ? r.inside
                                ? "Pass"
                                : "Detected"
                              : "Fail"
                            : busy && i === position
                              ? "Running"
                              : it.index === null
                                ? "Custom"
                                : it.expected}
                        </span>
                      </button>
                    );
                  })}
                </div>
                <div className="selection">
                  <div>
                    <strong>
                      {fmt(item.check.low)}–{fmt(item.check.high)}{" "}
                      {channel.unit}
                    </strong>
                    <small>Expected: {item.expected}</small>
                  </div>
                  <button disabled={!ready} onClick={() => start(item)}>
                    <Play />
                    Run test
                  </button>
                </div>
              </section>
            </div>
            {result && (
              <section className="verdict">
                <strong className={result.passed ? "pass" : "fail"}>
                  {result.passed
                    ? result.inside
                      ? "Pass"
                      : "Expected fault"
                    : "Fail"}{" "}
                  · {result.inside ? "Within limits" : "Outside limits"}
                </strong>
                <span>{result.message}</span>
                <span>
                  Min {fmt(result.min)} · Max {fmt(result.max)} {result.unit} ·
                  Worst at {fmt(result.time)} ms
                </span>
                {previous && (
                  <span>
                    Baseline: {previous.passed ? "Pass" : "Fail"} · Min{" "}
                    {fmt(previous.min)} · Max {fmt(previous.max)}{" "}
                    {previous.unit} · Δ min {fmt(result.min - previous.min)} · Δ
                    max {fmt(result.max - previous.max)} {result.unit}
                  </span>
                )}
              </section>
            )}
            <Trace
              board={board}
              scenario={scenario}
              check={item.check}
              rows={rows}
              mode={
                busy
                  ? solving
                    ? "Solving…"
                    : source === "spice"
                      ? "Solved trace"
                      : sourceLabel(source)
                  : result
                    ? run?.source === "spice"
                      ? "Solver result"
                      : "Recording · result"
                    : "Preview"
              }
            />
            <div className="channel">
              <label>
                Channel
                <select
                  value={channel.id}
                  disabled={busy}
                  onChange={(e) => chooseChannel(e.target.value)}
                >
                  {board.channels.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label} ({c.unit})
                    </option>
                  ))}
                </select>
              </label>
              <span>{channel.refs.join(" · ") || "No linked parts"}</span>
            </div>
            {modal === "custom" && (
              <Dialog title="Custom test" close={() => setModal(undefined)}>
                <Custom
                  fresh={source === "spice"}
                  board={board}
                  item={item}
                  save={(newItem) => {
                    setCustom(newItem);
                    select(all.length);
                    setRun(undefined);
                    setModal(undefined);
                    setBaseline("");
                  }}
                />
              </Dialog>
            )}
            {modal === "info" && (
              <Dialog title="Board profile" close={() => setModal(undefined)}>
                <strong>
                  {board.name} · {board.revision}
                </strong>
                <p>{board.limits}</p>
                <h3>Source hashes</h3>
                {Object.entries(board.hashes).map(([name, hash]) => (
                  <p key={name}>
                    {name}
                    <br />
                    <code>{hash}</code>
                  </p>
                ))}
              </Dialog>
            )}
          </>
        )}
        {modal === "history" && (
          <Dialog title="Run history" close={() => setModal(undefined)}>
            {!runs.length && <p>No saved runs yet.</p>}
            {runs.map((r) => {
              const b = boards.find((b) => b.id === r.board);
              return (
                <button
                  className="history"
                  disabled={r.status === "running"}
                  key={r.id}
                  onClick={() => void load(r)}
                >
                  <span>
                    <strong>{b ? `${b.name} · ${b.revision}` : r.board}</strong>
                    <small>
                      {stamp(r)} · {sourceLabel(r.source)}
                    </small>
                  </span>
                  <span>
                    {r.status}
                    <small>
                      {r.results.filter((v) => v.passed).length}/
                      {r.results.length} passed
                    </small>
                  </span>
                </button>
              );
            })}
          </Dialog>
        )}
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
