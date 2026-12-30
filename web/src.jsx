import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronDown,
  CircleHelp,
  FileText,
  Globe,
  Headphones,
  KeyRound,
  Laptop,
  MessageSquare,
  PanelLeft,
  Paperclip,
  Plus,
  ShieldCheck,
  Ticket,
  Trash2,
  Upload,
  Wifi,
  X,
  CalendarDays,
  Activity,
} from "lucide-react";
import "./style.css";

const workspace = (localStorage.resolveKey ||= Array.from(
  crypto.getRandomValues(new Uint8Array(32)),
  (b) => b.toString(16).padStart(2, "0"),
).join(""));
async function api(path, body, method = body ? "POST" : "GET") {
  const res = await fetch("/api/" + path, {
    method,
    headers: {
      "X-Workspace": workspace,
      ...(body instanceof File ? {} : { "Content-Type": "application/json" }),
    },
    body: body instanceof File ? body : JSON.stringify(body),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw Error(
      typeof err.detail === "string"
        ? err.detail
        : "Request failed. Please try again.",
    );
  }
  return res.json();
}
const topics = [
  [KeyRound, "Account access", "How do I reset my password?", "purple"],
  [Wifi, "Remote work", "How do I connect to the VPN?", "blue"],
  [Laptop, "IT equipment", "How do I request a new laptop?", "orange"],
  [CalendarDays, "Time off", "How much annual leave do I get?", "green"],
];
function Logo() {
  return (
    <svg viewBox="0 0 40 40" fill="none" aria-hidden="true">
      <rect width="40" height="40" rx="12" fill="#6744e8" />
      <path d="M9 14 20 8l11 6-11 6z" fill="white" />
      <path
        d="m9 20 11 6 11-6M9 26l11 6 11-6"
        stroke="white"
        strokeWidth="2.7"
        strokeLinejoin="round"
        strokeLinecap="round"
      />
    </svg>
  );
}
function Turn({ t, confirm }) {
  return (
    <article className="my-8">
      <div className="bubble">{t.question}</div>
      <div className="flex gap-3 items-center font-semibold">
        <span className="w-8">
          <Logo />
        </span>{" "}
        ResolveAI
      </div>
      <p className="my-4 leading-7">
        {t.answer}
        {t.sources.length > 0 && (
          <a
            href={"#s" + t.id}
            className="citation"
            onClick={() => {
              document.getElementById("s" + t.id).open = true;
            }}
          >
            [1]
          </a>
        )}
      </p>
      {t.sources.map((s) => (
        <details id={"s" + t.id} key={s.name} className="source">
          <summary>
            {s.url ? <Globe /> : <FileText />}
            <b>{s.name}</b> <small>{s.location}</small>
            <ChevronDown className="ml-auto" />
          </summary>
          <p className="p-4">
            {s.text}{" "}
            {s.url && (
              <a target="_blank" rel="noreferrer" href={s.url}>
                Open vendor page ↗
              </a>
            )}
          </p>
        </details>
      ))}
      <div className="flex gap-4 my-3 items-start text-sm text-slate-600 flex-wrap">
        <details className="grow">
          <summary>
            <Activity /> Agent trace · {t.trace.length} steps <ChevronDown />
          </summary>
          <ol className="pl-5 mt-2 list-decimal">
            {t.trace.map((x, i) => (
              <li key={i}>{x}</li>
            ))}
          </ol>
        </details>
        {t.ticket ? (
          <span className="flex gap-2">
            <Check />
            {t.ticket}
          </span>
        ) : (
          <button onClick={() => confirm(t)}>
            <Ticket />
            Open ticket
          </button>
        )}
      </div>
    </article>
  );
}
function App() {
  const [data, setData] = useState({ turns: [], docs: [] }),
    [thread, setThread] = useState(() => crypto.randomUUID()),
    [view, setView] = useState("Assistant"),
    [nav, setNav] = useState(false),
    [query, setQuery] = useState(""),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [modal, setModal] = useState(null),
    [ready, setReady] = useState(false);
  const input = useRef(),
    file = useRef(),
    scroll = useRef();
  const turns = data.turns.filter((t) => t.thread === thread),
    tickets = data.turns.filter((t) => t.ticket);
  const recent = Array.from(
    new Map([...data.turns].reverse().map((t) => [t.thread, t])).values(),
  );
  async function refresh() {
    setData(await api("workspace"));
    setReady(true);
  }
  useEffect(() => {
    refresh().catch(() => setError("Unable to connect. Reload to try again."));
  }, []);
  useEffect(() => {
    if (scroll.current) scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [turns.length, busy, thread, view]);
  function go(v, id) {
    setView(v);
    setNav(false);
    setError("");
    if (id) {
      setThread(id);
      setQuery("");
    }
  }
  async function run(label, work) {
    if (busy) return;
    setBusy(label);
    setError("");
    try {
      await work();
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy("");
    }
  }
  function ask(q) {
    if (!q.trim() || busy) return;
    setQuery("");
    run("Checking evidence…", async () => {
      try {
        await api("ask", { question: q.trim(), thread });
      } catch (e) {
        setQuery(q);
        throw e;
      }
    });
  }
  function upload(f) {
    if (!f) return;
    if (f.size > 2000000) return setError("Choose a file under 2 MB.");
    run("Indexing document…", async () => {
      await api("documents?name=" + encodeURIComponent(f.name), f);
      go("Knowledge base");
    });
  }
  const picker = () => file.current.click();
  return (
    <div className={"shell " + (nav ? "toggle" : "")}>
      <input
        hidden
        ref={file}
        type="file"
        accept=".txt,.docx,.pdf"
        onChange={(e) => {
          upload(e.target.files[0]);
          e.target.value = "";
        }}
      />
      {nav && (
        <button
          aria-label="Close menu"
          className="backdrop md:hidden"
          onClick={() => setNav(false)}
        />
      )}
      <aside>
        <div className="brand">
          <span className="w-9">
            <Logo />
          </span>
          ResolveAI
          <button
            className="ml-auto md:hidden"
            onClick={() => setNav(false)}
            aria-label="Close sidebar"
          >
            <X />
          </button>
        </div>
        <button
          className="primary my-6"
          onClick={() => go("Assistant", crypto.randomUUID())}
        >
          <Plus /> New conversation
        </button>
        {[
          [MessageSquare, "Assistant"],
          [BookOpen, "Knowledge base"],
          [Ticket, "My tickets"],
        ].map(([Icon, v], i) => (
          <button
            key={v}
            className={"nav " + (view === v ? "active" : "")}
            onClick={() => go(v)}
          >
            <Icon />
            {v}
            {i > 0 && (
              <small className="ml-auto">
                {i === 1 ? data.docs.length : tickets.length}
              </small>
            )}
          </button>
        ))}
        <div className="label">Recent chats</div>
        <div className="grow overflow-auto">
          {recent.length ? (
            recent.map((t) => (
              <button
                key={t.thread}
                className={
                  "nav " +
                  (thread === t.thread && view === "Assistant" ? "active" : "")
                }
                onClick={() => go("Assistant", t.thread)}
              >
                <MessageSquare />
                <span className="truncate">{t.question}</span>
              </button>
            ))
          ) : (
            <p className="px-3 text-sm text-slate-500">No conversations yet</p>
          )}
        </div>
        <button className="nav" onClick={() => setModal("help")}>
          <CircleHelp /> Demo guide
        </button>
        <div className="profile">
          <span>AD</span>
          <div>
            Atlas Demo<small>Personal workspace</small>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <button aria-label="Toggle sidebar" onClick={() => setNav(!nav)}>
            <PanelLeft />
          </button>
          <span className="border-l border-slate-200 pl-5 font-semibold">
            {view}
          </span>
          <small className="status">
            <i className={ready ? "online" : ""} />
            {ready ? "System online" : "Connecting"}
          </small>
        </header>
        {error && (
          <div className="p-3 text-center text-red-700 bg-red-50" role="alert">
            {error}
          </div>
        )}
        <section
          ref={scroll}
          className={
            "scroll " + (!turns.length && view === "Assistant" ? "welcome" : "")
          }
        >
          <div className="wrap">
            {view === "Assistant" ? (
              turns.length ? (
                turns.map((t) => <Turn key={t.id} t={t} confirm={setModal} />)
              ) : (
                <div className="intro">
                  <div className="hero">
                    <Logo />
                  </div>
                  <h1>How can I help you today?</h1>
                  <p>
                    Ask about IT support, company policies or workplace tools.
                  </p>
                  <div className="grid sm:grid-cols-2 gap-3.5 mt-9">
                    {topics.map(([Icon, title, q, color]) => (
                      <button
                        disabled={!!busy}
                        className="topic"
                        key={title}
                        onClick={() => ask(q)}
                      >
                        <span className={color}>
                          <Icon />
                        </span>
                        <strong>{title}</strong>
                        <ArrowUpRight className="ml-auto text-slate-400" />
                        <div>{q}</div>
                      </button>
                    ))}
                  </div>
                </div>
              )
            ) : view === "Knowledge base" ? (
              <div className="page">
                <h1>Knowledge base</h1>
                <p>
                  Use synthetic files only. Uploads are scoped to this browser.
                  A matching upload name replaces the old version.
                </p>
                <button className="drop" disabled={!!busy} onClick={picker}>
                  <Upload /> Add PDF, DOCX or TXT · 2 MB max
                </button>
                {data.docs.map((d) => (
                  <div className="row" key={d.name + d.demo}>
                    <FileText />
                    <span>
                      {d.name}
                      <small>
                        {d.demo ? "Atlas sample" : "Your upload"} · {d.chunks}{" "}
                        passages
                      </small>
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="page">
                <h1>My tickets</h1>
                <p>
                  Local demo records only. No requests are sent to a service
                  desk.
                </p>
                {tickets.length ? (
                  [...tickets].reverse().map((t) => (
                    <button
                      className="row"
                      key={t.id}
                      onClick={() => go("Assistant", t.thread)}
                    >
                      <Ticket />
                      <span>
                        {t.question}
                        <small>{t.ticket} · Open</small>
                      </span>
                      <ArrowUpRight className="ml-auto" />
                    </button>
                  ))
                ) : (
                  <div className="row">
                    Choose Open ticket below an answer to start a request.
                  </div>
                )}
              </div>
            )}
            {busy && (
              <p role="status" className="animate-pulse text-violet-700 my-4">
                {busy}
              </p>
            )}
          </div>
        </section>
        {view === "Assistant" && (
          <footer>
            <form
              className="wrap"
              onSubmit={(e) => {
                e.preventDefault();
                ask(query);
              }}
            >
              <button
                type="button"
                aria-label="Upload document"
                onClick={picker}
              >
                <Paperclip />
              </button>
              <textarea
                aria-label="Question"
                rows="1"
                maxLength="600"
                placeholder="Ask ResolveAI anything…"
                ref={input}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    ask(query);
                  }
                }}
              />
              <button
                disabled={!!busy || !query.trim()}
                aria-label="Send question"
                className="send"
              >
                <ArrowUp />
              </button>
            </form>
            <small>
              <ShieldCheck />
              Synthetic demo only. Keep personal and company data out.
            </small>
          </footer>
        )}
      </main>
      {modal && (
        <div className="overlay">
          <div role="dialog" aria-modal="true" className="dialog">
            <button
              aria-label="Cancel"
              className="float-right"
              onClick={() => setModal(null)}
            >
              <X />
            </button>
            {modal === "help" ? (
              <>
                <h2>Demo guide</h2>
                <p>
                  Explore fictional Atlas policies or add a synthetic document.
                  Expand a source to inspect the passage and Agent trace to see
                  how it was selected. Each question stands alone.
                </p>
                <p>
                  Only fixed vendor searches can leave the app for search.
                  Optional Groq processing uses Atlas samples only. History
                  belongs to this browser and may disappear on host restart.
                </p>
                <button
                  className="text-red-700"
                  onClick={() => setModal("clear")}
                >
                  <Trash2 /> Clear workspace
                </button>
              </>
            ) : (
              <>
                <h2>
                  {modal === "clear"
                    ? "Clear workspace?"
                    : "Open a demo ticket?"}
                </h2>
                <p>
                  {modal === "clear"
                    ? "Delete all your chats, uploads and tickets permanently."
                    : "This saves the following message as a local support request. No email is sent."}
                </p>
                {modal.question && <blockquote>{modal.question}</blockquote>}
                <div className="flex justify-end gap-4 mt-6">
                  <button onClick={() => setModal(null)}>Cancel</button>
                  <button
                    className="primary"
                    onClick={() => {
                      setModal(null);
                      run("Saving…", async () => {
                        if (modal === "clear") {
                          await api("workspace", undefined, "DELETE");
                          go("Assistant", crypto.randomUUID());
                        } else
                          await api("turns/" + modal.id + "/ticket", {
                            confirmed: true,
                          });
                      });
                    }}
                  >
                    {modal === "clear" ? "Delete all" : "Confirm ticket"}
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
