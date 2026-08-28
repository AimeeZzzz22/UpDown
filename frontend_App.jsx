import { useState, useRef, useEffect } from "react";

// Point this at your running backend (see server.py — uvicorn server:app --port 8000)
const API_URL = "http://localhost:8000/api/chat";

const BLOCKER_LABELS = {
  ambiguity: "Ambiguity",
  fear: "Fear / perfectionism",
  overwhelm: "Overwhelm",
  low_energy: "Low energy",
};

function Pill({ children, tone = "default" }) {
  const tones = {
    default: "bg-neutral-100 text-neutral-600",
    accent: "bg-emerald-50 text-emerald-700",
    muted: "bg-neutral-50 text-neutral-400 border border-neutral-200",
  };
  return (
    <span
      className={`inline-flex items-center text-[11px] font-medium tracking-wide uppercase px-2.5 py-1 rounded-full ${tones[tone]}`}
    >
      {children}
    </span>
  );
}

function Dot({ n, active }) {
  return (
    <div
      className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-mono flex-shrink-0 z-10 border ${
        active
          ? "bg-neutral-900 text-white border-neutral-900"
          : "bg-white text-neutral-300 border-neutral-200"
      }`}
    >
      {n}
    </div>
  );
}

function TrailStep({ step, index }) {
  const base =
    "flex gap-3 pb-6 relative opacity-0 animate-[fadein_0.4s_ease_forwards]";
  const style = { animationDelay: `${index * 80}ms` };

  if (step.type === "diagnosis") {
    return (
      <div className={base} style={style}>
        <Dot n={index + 1} active />
        <div>
          <div className="font-semibold text-sm text-neutral-900">
            Blocker diagnosed
          </div>
          <div className="text-[13px] text-neutral-500 mt-1 leading-relaxed">
            {step.reasoning}
          </div>
          <div className="mt-2">
            <Pill>{BLOCKER_LABELS[step.blocker_type] || step.blocker_type}</Pill>
          </div>
        </div>
      </div>
    );
  }

  if (step.type === "memory_check") {
    const history = step.history;
    const hasData = history && typeof history === "object" && !history.history;
    return (
      <div className={base} style={style}>
        <Dot n={index + 1} active />
        <div>
          <div className="font-semibold text-sm text-neutral-900">
            Memory checked
          </div>
          <div className="text-[13px] text-neutral-500 mt-1 leading-relaxed">
            Past outcomes for {BLOCKER_LABELS[step.blocker_type] || step.blocker_type} blockers.
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {hasData ? (
              Object.entries(history).map(([strategy, counts]) => (
                <Pill key={strategy} tone="accent">
                  {strategy} — {counts.worked}/{counts.worked + counts.did_not_work}
                </Pill>
              ))
            ) : (
              <Pill tone="muted">no prior data yet</Pill>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (step.type === "outcome_logged") {
    return (
      <div className={base} style={style}>
        <Dot n={index + 1} active />
        <div>
          <div className="font-semibold text-sm text-neutral-900">
            Outcome logged
          </div>
          <div className="text-[13px] text-neutral-500 mt-1 leading-relaxed">
            "{step.strategy}" — {BLOCKER_LABELS[step.blocker_type] || step.blocker_type}
          </div>
          <div className="mt-2">
            <Pill tone={step.worked ? "accent" : "muted"}>
              {step.worked ? "worked" : "did not work"}
            </Pill>
          </div>
        </div>
      </div>
    );
  }

  return null; // "reply" steps render as chat bubbles, not trail nodes
}

function StatBlock({ value, label }) {
  return (
    <div className="text-left">
      <div className="text-3xl font-semibold text-neutral-900 tracking-tight">
        {value}
      </div>
      <div className="text-xs text-neutral-500 mt-0.5">{label}</div>
    </div>
  );
}

export default function UpDownApp() {
  const [messages, setMessages] = useState([
    { role: "agent", text: "Hey — what are you avoiding right now?" },
  ]);
  const [trail, setTrail] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState(null);
  const [error, setError] = useState(null);
  const chatEndRef = useRef(null);

  const outcomesLogged = trail.filter((s) => s.type === "outcome_logged");
  const winCount = outcomesLogged.filter((s) => s.worked).length;
  const diagnosisCount = trail.filter((s) => s.type === "diagnosis").length;

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function sendMessage() {
    const text = input.trim();
    if (!text || loading) return;

    setMessages((m) => [...m, { role: "user", text }]);
    setInput("");
    setLoading(true);
    setError(null);

    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          user_id: "demo_user",
          session_id: sessionId,
        }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || `Request failed (${res.status})`);
      }

      const data = await res.json();
      setSessionId(data.session_id);
      setTrail((t) => [...t, ...data.trail.filter((s) => s.type !== "reply")]);
      if (data.reply) {
        setMessages((m) => [...m, { role: "agent", text: data.reply }]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-white text-neutral-900 font-sans">
      <style>{`
        @keyframes fadein { to { opacity: 1; } }
        .trail-line { position: relative; }
        .trail-line::before {
          content: '';
          position: absolute;
          left: 11px;
          top: 26px;
          bottom: 0;
          width: 1px;
          background: #e5e5e5;
        }
      `}</style>

      <div className="max-w-5xl mx-auto px-6 py-10">
        {/* Header, mirroring the portfolio's hero pattern: badge + title + stats */}
        <div className="mb-10">
          <div className="inline-flex items-center gap-1.5 mb-4">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
            <span className="text-[11px] font-medium uppercase tracking-wide text-neutral-500">
              Live — connected to a real ADK agent
            </span>
          </div>
          <h1 className="text-4xl font-semibold tracking-tight mb-2">
            UpDown
          </h1>
          <p className="text-neutral-500 max-w-lg text-[15px] leading-relaxed">
            An accountability partner that diagnoses why you're stuck and
            shows its reasoning before it suggests anything.
          </p>

          <div className="flex gap-10 mt-8 pt-6 border-t border-neutral-100">
            <StatBlock value={diagnosisCount} label="blockers diagnosed" />
            <StatBlock value={winCount} label="strategies that worked" />
            <StatBlock
              value={sessionId ? sessionId.slice(0, 8) : "—"}
              label="session id"
            />
          </div>
        </div>

        {error && (
          <div className="mb-6 text-sm bg-red-50 text-red-700 border border-red-100 rounded-lg px-4 py-3">
            {error} — make sure the backend is running (
            <code className="font-mono text-xs">
              uvicorn server:app --port 8000
            </code>
            ).
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-[1.3fr_1fr] gap-6">
          {/* Chat */}
          <div className="bg-white border border-neutral-200 rounded-2xl p-6">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-neutral-400 mb-4">
              Conversation
            </h2>
            <div className="h-[420px] overflow-y-auto flex flex-col gap-3 pr-1">
              {messages.map((m, i) => (
                <div
                  key={i}
                  className={`max-w-[78%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
                    m.role === "user"
                      ? "self-end bg-neutral-900 text-white rounded-br-sm"
                      : "self-start bg-neutral-50 border border-neutral-100 rounded-bl-sm"
                  }`}
                >
                  {m.text}
                </div>
              ))}
              {loading && (
                <div className="self-start bg-neutral-50 border border-neutral-100 rounded-2xl rounded-bl-sm px-4 py-2.5 text-sm text-neutral-400">
                  thinking…
                </div>
              )}
              <div ref={chatEndRef} />
            </div>
            <div className="flex gap-2 mt-4">
              <input
                className="flex-1 border border-neutral-200 rounded-lg px-3 py-2.5 text-sm outline-none focus:border-neutral-900 transition-colors"
                placeholder="What are you stuck on?"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && sendMessage()}
                disabled={loading}
              />
              <button
                onClick={sendMessage}
                disabled={loading || !input.trim()}
                className="bg-neutral-900 text-white text-sm font-medium px-5 py-2.5 rounded-lg disabled:opacity-30 hover:bg-neutral-800 transition-colors"
              >
                Send
              </button>
            </div>
          </div>

          {/* Reasoning trail */}
          <div className="bg-white border border-neutral-200 rounded-2xl p-6">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-neutral-400 mb-4">
              Reasoning trail
            </h2>
            {trail.length === 0 ? (
              <div className="text-sm text-neutral-400 italic leading-relaxed">
                Send a message — each real tool call the agent makes will
                appear here as it happens.
              </div>
            ) : (
              <div className="trail-line">
                {trail.map((step, i) => (
                  <TrailStep key={i} step={step} index={i} />
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
