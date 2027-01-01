"use client";
import { useEffect, useRef, useState } from "react";
import type { Root, Element, ElementContent } from "hast";
import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import {
  ArrowUp,
  ArrowUpRight,
  Square,
  Copy,
  Check,
  Code2,
  RotateCcw,
  FileCode2,
  GitPullRequest,
  Terminal,
  BookOpen,
  ThumbsUp,
  ThumbsDown,
  ShieldAlert,
  Database,
  FileSearch,
  FileText,
  ChevronDown,
  ExternalLink,
  Play,
  RefreshCw,
  Trash2,
} from "lucide-react";
import {
  stream,
  workspace,
  type Role,
  type Language,
  type Status,
  type History,
  type Diff,
  type Result,
  type SamplingParams,
  type ToolActivity,
  type SourcePassage,
} from "../api";
import "highlight.js/styles/github-dark.css";

// Convert only plain Markdown text. Code, existing links and unknown IDs stay intact.
function referenceLinks(count: number) {
  return () => (tree: Root) => {
    function visit(node: Element) {
      if (["pre", "code", "a"].includes(node.tagName)) return;
      node.children = node.children.flatMap((child): ElementContent[] => {
        if (child.type === "element") visit(child);
        if (child.type !== "text") return [child];
        return child.value.split(/(\[\d+\])/g).map((value): ElementContent => {
          const n = Number(value.match(/^\[(\d+)\]$/)?.[1]);
          const text = { type: "text" as const, value };
          if (!(n > 0 && n <= count)) return text;
          return {
            type: "element",
            tagName: "a",
            properties: { href: "#source-" + n },
            children: [text],
          };
        });
      });
    }
    for (const child of tree.children)
      if (child.type === "element") visit(child);
  };
}

function Markdown({
  text,
  citations = [],
  show,
}: {
  text: string;
  citations?: string[];
  show?: (index: number) => void;
}) {
  return (
    <div className="markdown" dir="auto">
      <ReactMarkdown
        rehypePlugins={[referenceLinks(citations.length), rehypeHighlight]}
        components={{
          a: ({ href, children }) => {
            const n = Number(href?.match(/^#source-(\d+)$/)?.[1]);
            return show && citations[n - 1] ? (
              <button
                className="cite-number"
                title={citations[n - 1]}
                aria-label={"Open reference " + n + " " + citations[n - 1]}
                onClick={() => show(n - 1)}
              >
                {n}
              </button>
            ) : (
              <a href={href}>{children}</a>
            );
          },
          pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}

function CodeBlock({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLPreElement>(null);
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(ref.current?.textContent || "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="codeblock">
      <div className="codeblock-head">
        <span>code</span>
        <button type="button" onClick={copy}>
          {copied ? <Check size={12} /> : <Copy size={12} />}
          {copied ? "Copied" : "Copy code"}
        </button>
      </div>
      <pre ref={ref}>{children}</pre>
    </div>
  );
}

function parseRef(ref: string): {
  path: string;
  line: number;
  endLine?: number;
} {
  const [pathPart, rangePart] = ref.split(":");
  if (!rangePart) return { path: pathPart, line: 1 };
  const [startRaw, endRaw] = rangePart.split("-");
  const start = parseInt(startRaw, 10) || 1;
  const end = endRaw ? parseInt(endRaw, 10) || start : undefined;
  return { path: pathPart, line: start, endLine: end };
}

type Selection = { refs: string[]; index: number; passages?: SourcePassage[] };
function SourceViewer({
  selection,
  role,
  sid,
  select,
  open,
}: {
  selection: Selection;
  role: Role;
  sid: string;
  select: (value: Selection | null) => void;
  open: Props["open"];
}) {
  const { refs, index, passages } = selection;
  const { path, line, endLine } = parseRef(refs[index]);
  const pdf = path.toLowerCase().endsWith(".pdf");
  const passage = passages?.find(
    (p) =>
      p.source === path &&
      p.lignes[0] <= line &&
      p.lignes[1] >= (endLine ?? line),
  );
  const [content, setContent] = useState<string>();
  const [error, setError] = useState(false);
  const hit = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let active = true;
    const escape = (e: KeyboardEvent) => {
      if (e.key === "Escape") select(null);
    };
    document.addEventListener("keydown", escape);
    if (!pdf)
      workspace(role, sid)
        .file(path)
        .then((file) => {
          if (active) setContent(file.content);
        })
        .catch(() => {
          if (active) setError(true);
        });
    return () => {
      active = false;
      document.removeEventListener("keydown", escape);
    };
  }, [path, pdf, role, sid, select]);
  useEffect(() => {
    hit.current?.scrollIntoView({ block: "center" });
  }, [content, line]);
  const lines = content?.split("\n");
  return (
    <aside className="source-viewer" aria-label="Source viewer">
      <header>
        <strong>{path}</strong>
        <button
          className="secondary"
          onClick={() => select(null)}
          aria-label="Close source"
        >
          ×
        </button>
      </header>
      <header>
        <button
          disabled={!index}
          onClick={() => select({ ...selection, index: index - 1 })}
        >
          ‹ Previous
        </button>
        <span>
          {pdf ? "Page " : "Line "}
          {line}
          {endLine && endLine !== line ? "–" + endLine : ""}
        </span>
        <button
          disabled={index === refs.length - 1}
          onClick={() => select({ ...selection, index: index + 1 })}
        >
          Next ›
        </button>
      </header>
      {pdf ? (
        <>
          {passage && <blockquote dir="auto">{passage.texte}</blockquote>}
          <iframe
            title={path}
            src={workspace(role, sid).pdf(path) + "#page=" + line}
          />
          <a
            target="_blank"
            rel="noreferrer"
            href={workspace(role, sid).pdf(path) + "#page=" + line}
          >
            Open original PDF ↗
          </a>
        </>
      ) : error ? (
        <p role="alert">Source unavailable or access denied.</p>
      ) : !lines ? (
        <p>Loading source…</p>
      ) : (
        <>
          {line > lines.length && (
            <p role="alert">The cited line is no longer available.</p>
          )}
          <div className="source-lines" dir="ltr">
            {lines.map((value, i) => (
              <div
                key={i}
                ref={i + 1 === line ? hit : null}
                className={
                  i + 1 >= line && i + 1 <= (endLine ?? line)
                    ? "source-hit"
                    : ""
                }
              >
                <span>{i + 1}</span>
                {value}
              </div>
            ))}
          </div>
          <button
            className="secondary"
            onClick={() => open(path, line, undefined, endLine)}
          >
            Open in Repository ↗
          </button>
        </>
      )}
    </aside>
  );
}

function isRagTool(t: ToolActivity): boolean {
  if (t.kind === "rag" || t.kind === "pdf" || t.kind === "doc") return true;
  return /rag|search|cherch|pdf|doc/i.test(t.nom);
}

function ToolIcon({ tool }: { tool: ToolActivity }) {
  const lower = tool.nom.toLowerCase();
  if (tool.kind === "pdf" || lower.includes("pdf"))
    return <FileSearch size={13} />;
  if (isRagTool(tool)) return <Database size={13} />;
  if (tool.kind === "test" || lower.includes("test")) return <Play size={13} />;
  if (tool.kind === "diff" || lower.includes("correction"))
    return <GitPullRequest size={13} />;
  return <FileCode2 size={13} />;
}

type Props = {
  role: Role;
  history: History;
  status: Status;
  selectedModel: string;
  refresh: () => Promise<void>;
  open: (path: string, line: number, diff?: Diff, endLine?: number) => void;
  busy: (v: boolean) => void;
};

export function ChatWorkspace({
  role,
  history,
  status,
  selectedModel,
  refresh,
  open,
  busy,
}: Props) {
  const [selection, select] = useState<Selection | null>(null);
  const [prompt, setPrompt] = useState(""),
    [lang, setLang] = useState<Language>("en"),
    [intent, setIntent] = useState(""),
    [live, setLive] = useState(""),
    [question, setQuestion] = useState(""),
    [events, setEvents] = useState<ToolActivity[]>([]),
    [meta, setMeta] = useState<{
      intent?: string;
      model?: string;
      parameters?: SamplingParams;
    } | null>(null),
    [error, setError] = useState(""),
    [running, setRunning] = useState(false),
    [copiedIdx, setCopiedIdx] = useState<number | null>(null),
    [expandedSource, setExpandedSource] = useState<string | null>(null),
    [feedback, setFeedback] = useState<
      Record<number, "up" | "down" | undefined>
    >({});

  const controller = useRef<AbortController | null>(null),
    tail = useRef<HTMLDivElement>(null);

  const isExternal = status.mode === "api_demo";
  const [allowFreeText, setAllowFreeText] = useState(false);
  const [memoryBusy, setMemoryBusy] = useState(false);
  const summaryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(
    () => () => {
      controller.current?.abort();
      if (summaryTimer.current) clearTimeout(summaryTimer.current);
    },
    [],
  );
  useEffect(() => {
    tail.current?.scrollIntoView({ block: "nearest" });
  }, [live, history.turns.length]);

  async function send(q: string) {
    if (running || !q.trim()) return;
    const abort = new AbortController();
    controller.current = abort;
    setPrompt("");
    setQuestion(q);
    setEvents([]);
    setMeta(null);
    setError("");
    setLive("");
    setRunning(true);
    busy(true);
    try {
      await stream(
        {
          role,
          session_id: history.id,
          language: lang,
          type_demande: intent || null,
          question: q,
          model: isExternal ? selectedModel : undefined,
          allow_external_free_text: isExternal ? allowFreeText : false,
        },
        abort.signal,
        (kind, data) => {
          if (kind === "meta" && data && typeof data === "object") {
            const m = data as {
              intent?: string;
              model?: string;
              parameters?: SamplingParams;
            };
            setMeta({
              intent: m.intent,
              model: m.model,
              parameters: m.parameters,
            });
          }
          if (kind === "delta") setLive((v) => v + data);
          if (kind === "tool")
            setEvents((v) => {
              const tool = data as ToolActivity;
              return [
                ...v.filter((t) => !tool.step || t.step !== tool.step),
                tool,
              ];
            });
          if (kind === "warning")
            setEvents((v) => [
              ...v,
              { nom: String(data), statut: "warning", kind: "warning" },
            ]);
        },
      );
      await refresh();
      setQuestion("");
      setMeta(null);
      if (summaryTimer.current) clearTimeout(summaryTimer.current);
      summaryTimer.current = setTimeout(() => {
        void refresh();
      }, 2500);
    } catch (e) {
      setError(abort.signal.aborted ? "Generation stopped." : String(e));
      setPrompt(q);
    } finally {
      setRunning(false);
      busy(false);
    }
  }

  async function copyResponse(idx: number, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIdx(idx);
      setTimeout(() => setCopiedIdx((c) => (c === idx ? null : c)), 1600);
    } catch {
      // Clipboard unavailable
    }
  }

  function answer(r: Result, idx: number, sourceQuestion: string) {
    const vote = feedback[idx];
    return (
      <div className="assistant-row">
        <div className="assistant-gutter">
          <div className="gutter-emblem" title="ILIACode" style={{ padding: 0, overflow: "hidden" }}>
            <img
              src="/logo_ilia_code.jpeg"
              alt="ILIACode"
              width={28}
              height={28}
              style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
            />
          </div>
          <div className="gutter-pill">
            <button
              type="button"
              title="Copy response"
              aria-label="Copy response"
              onClick={() => copyResponse(idx, r.reponse)}
            >
              {copiedIdx === idx ? <Check size={14} /> : <Copy size={14} />}
            </button>
            <button
              type="button"
              title="Retry this prompt"
              aria-label="Regenerate response"
              disabled={running}
              onClick={() => send(sourceQuestion)}
            >
              <RotateCcw size={14} />
            </button>
            <button
              type="button"
              title="Helpful"
              aria-label="Mark response helpful"
              className={vote === "up" ? "liked" : ""}
              onClick={() =>
                setFeedback((f) => ({
                  ...f,
                  [idx]: vote === "up" ? undefined : "up",
                }))
              }
            >
              <ThumbsUp size={14} />
            </button>
            <button
              type="button"
              title="Needs improvement"
              aria-label="Mark response unhelpful"
              className={vote === "down" ? "disliked" : ""}
              onClick={() =>
                setFeedback((f) => ({
                  ...f,
                  [idx]: vote === "down" ? undefined : "down",
                }))
              }
            >
              <ThumbsDown size={14} />
            </button>
          </div>
        </div>

        <div className="assistant-card">
          <div className="byline">
            <span style={{ color: "var(--ink)" }}>ILIACode</span>
            <span className="badge accent">{r.type_demande_detecte}</span>
            {r.mode === "api_demo" && (
              <span className="badge warn">External API</span>
            )}
            {r.mode === "mock" && <span className="badge">Simulated</span>}
            {r.parameters && (
              <span
                className="params-pill"
                title="Resolved decoding parameters"
              >
                temp {r.parameters.temperature} · top-p {r.parameters.top_p} ·
                max {r.parameters.max_tokens}
              </span>
            )}
          </div>

          {r.verdict_securite === "BLOCKED" && (
            <div className="status-box danger" style={{ marginBottom: 10 }}>
              <strong>Security warning · BLOCKED</strong>
            </div>
          )}

          <Markdown
            text={r.reponse}
            citations={r.citations}
            show={(index) =>
              select({ refs: r.citations ?? [], index, passages: r.passages })
            }
          />

          {r.security && (
            <details className="security-inspector">
              <summary>
                <ShieldAlert size={14} /> Security checks ·{" "}
                {r.verdict_securite === "BLOCKED"
                  ? "Blocked"
                  : r.security.output}
              </summary>
              <dl>
                <dt>Input policy</dt>
                <dd>{r.security.input}</dd>
                <dt>Detector available</dt>
                <dd>
                  {r.security.detector === "lexical"
                    ? "Rules + lexical fallback"
                    : "Rules + Qwen3"}
                </dd>
                <dt>Retrieved passages</dt>
                <dd>
                  {r.security.checked
                    ? r.security.checked +
                      " checked · " +
                      r.security.withheld +
                      " withheld"
                    : "None screened"}
                </dd>
                <dt>Output review</dt>
                <dd>{r.security.output}</dd>
                {r.security.category && (
                  <>
                    <dt>Policy category</dt>
                    <dd>{r.security.category}</dd>
                  </>
                )}
                <dt>Request ID</dt>
                <dd>{r.request_id}</dd>
              </dl>
              {r.security.input === "BLOCKED" ? (
                <p>Generation and tools were skipped.</p>
              ) : (
                <p>
                  Checks cover recognized secrets, prompt markers, source
                  permissions and selected code patterns.
                </p>
              )}
            </details>
          )}

          {(r.sources.length > 0 || r.diff_propose) && (
            <div className="sources-block">
              <div className="sources-head">
                <span>
                  <Database size={12} /> Sources ({r.sources.length}) ·{" "}
                  {r.citations?.length ?? 0} cited
                </span>
                {r.citations?.some((s) =>
                  s.split(":")[0].toLowerCase().endsWith(".pdf"),
                ) && <span className="badge accent">PDF cited</span>}
              </div>

              <div className="source-list">
                {r.sources.map((s, sourceIndex) => {
                  const ref = parseRef(s);
                  const isPdf = ref.path.toLowerCase().endsWith(".pdf");
                  const isDoc = ref.path.toLowerCase().endsWith(".md");
                  const passage: SourcePassage | undefined = r.passages?.find(
                    (p) =>
                      p.source === ref.path &&
                      (!ref.endLine ||
                        (p.lignes?.[0] === ref.line &&
                          p.lignes?.[1] === ref.endLine)),
                  );
                  const key = `${idx}:${s}`;
                  const isOpen = expandedSource === key;
                  return (
                    <div className="source-card" key={key}>
                      <div className="source-card-row">
                        <button
                          type="button"
                          className="source-jump"
                          title={`Open ${ref.path} at ${isPdf ? "page" : "line"} ${ref.line}`}
                          onClick={() =>
                            select({
                              refs: r.sources,
                              index: sourceIndex,
                              passages: r.passages,
                            })
                          }
                        >
                          {isPdf || isDoc ? (
                            <FileText size={14} />
                          ) : (
                            <FileCode2 size={14} />
                          )}
                          <span>
                            {r.citations?.includes(s)
                              ? "[" + (r.citations.indexOf(s) + 1) + "] "
                              : ""}
                            {isPdf ? ref.path + " · p. " + ref.line : s}
                          </span>
                          {isPdf && <span className="badge">PDF</span>}
                          {passage?.score_rrf !== undefined && (
                            <span className="score-pill">
                              RRF {passage.score_rrf.toFixed(4)}
                            </span>
                          )}
                          <ExternalLink size={12} className="jump-icon" />
                        </button>
                        {passage && (
                          <button
                            type="button"
                            className="source-preview-btn"
                            aria-expanded={isOpen}
                            onClick={() =>
                              setExpandedSource(isOpen ? null : key)
                            }
                          >
                            {isOpen ? "Hide" : "Preview"}
                            <ChevronDown
                              size={12}
                              style={{
                                transform: isOpen ? "rotate(180deg)" : "none",
                                transition: "transform 0.15s ease",
                              }}
                            />
                          </button>
                        )}
                      </div>
                      {isOpen && passage && (
                        <pre className="source-snippet" dir="auto">
                          {passage.texte}
                        </pre>
                      )}
                    </div>
                  );
                })}
              </div>

              {r.diff_propose && (
                <div className="actions" style={{ marginTop: 8 }}>
                  <button
                    className="chip-btn"
                    onClick={() =>
                      open(r.diff_propose!.path, 1, r.diff_propose!, 3)
                    }
                  >
                    <GitPullRequest size={14} />
                    Review correction
                  </button>
                </div>
              )}
            </div>
          )}

          {r.outils_utilises.length > 0 && (
            <details
              className="tool-details"
              open={r.outils_utilises.some(isRagTool)}
            >
              <summary>
                <span className="tool-summary-left">
                  <Database size={12} />
                  Agent activity · {r.outils_utilises.length}
                </span>
                {r.outils_utilises.some(isRagTool) && (
                  <span className="badge ok">
                    {r.mode === "mock" ? "Simulated RAG" : "RAG search"}
                  </span>
                )}
              </summary>
              {r.request_id && <small>Request {r.request_id}</small>}
              <div className="tool-timeline">
                {r.outils_utilises.map((t, i) => {
                  const targetRef = t.target ? parseRef(t.target) : null;
                  return (
                    <div className="tool-entry" key={i}>
                      <div className="tool-row">
                        <span className="tool-name">
                          <ToolIcon tool={t} />
                          <span>{t.nom}</span>
                          {t.kind && (
                            <span className="badge">
                              {t.kind.toUpperCase()}
                            </span>
                          )}
                        </span>
                        <span
                          className={
                            "badge " + (t.statut === "ok" ? "ok" : "warn")
                          }
                        >
                          {t.statut}
                          {t.duration_ms !== undefined &&
                            " · " + t.duration_ms + " ms"}
                        </span>
                      </div>
                      {(t.detail || targetRef) && (
                        <div className="tool-detail-row">
                          {t.detail && <span>{t.detail}</span>}
                          {targetRef && (
                            <button
                              type="button"
                              className="tool-link"
                              onClick={() =>
                                select({
                                  refs: [t.target!],
                                  index: 0,
                                  passages: r.passages,
                                })
                              }
                            >
                              Open {t.target}
                              <ExternalLink size={11} />
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </details>
          )}
        </div>
      </div>
    );
  }

  const suggestions = [
    {
      icon: Code2,
      title: "Review a correction",
      desc: "Inspect the zero-amount boundary bug and review a proposed patch.",
      q: status.prompts[lang],
    },
    {
      icon: Terminal,
      title: "Explore a failing test",
      desc: "Generate a focused pytest case for the zero boundary condition.",
      q: {
        en: "Write a test for a zero amount.",
        fr: "Écris un test du montant zéro.",
        darija: "كتب test ديال الصفر.",
        ar: "اكتب اختبارًا لحالة المبلغ صفر.",
      }[lang],
    },
    {
      icon: BookOpen,
      title: "Explain the source",
      desc: "Trace the validation logic in English, French, Darija, or Arabic.",
      q: {
        en: "Explain the validation rule.",
        fr: "Explique la règle de validation.",
        darija: "شرح ليا هاد الشرط.",
        ar: "اشرح قاعدة التحقق من المبلغ.",
      }[lang],
    },
  ];

  return (
    <div className="chat-split">
      <section className="chat">
        <div className="thread">
          {(history.turns.length > 0 || Boolean(history.summary)) && (
            <details className="tool-activity" style={{ marginBottom: 14 }}>
              <summary>
                <span className="tool-summary-left">
                  <BookOpen size={14} />
                  <span>
                    Mémoire · Résumé de la conversation ({history.turns.length}{" "}
                    {history.turns.length > 1 ? "tours" : "tour"})
                  </span>
                </span>
                <span className="badge">
                  {history.summary ? "Résumé prêt" : "En cours…"}
                </span>
              </summary>
              <div style={{ padding: "10px 12px", fontSize: 13, lineHeight: 1.5 }}>
                <p style={{ margin: "0 0 10px", whiteSpace: "pre-wrap" }} dir="auto">
                  {history.summary ||
                    "Le résumé de la conversation est en cours de génération en arrière-plan. Cliquez sur Actualiser dans quelques secondes."}
                </p>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <button
                    type="button"
                    className="secondary"
                    disabled={memoryBusy || running}
                    onClick={async () => {
                      setMemoryBusy(true);
                      try {
                        await refresh();
                      } finally {
                        setMemoryBusy(false);
                      }
                    }}
                  >
                    <RefreshCw size={12} /> Actualiser le résumé
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    disabled={memoryBusy || running}
                    onClick={async () => {
                      if (
                        !window.confirm(
                          "Effacer le résumé et l'historique actif de cette conversation ?",
                        )
                      )
                        return;
                      setMemoryBusy(true);
                      try {
                        await workspace(role, history.id).reset();
                        await refresh();
                      } finally {
                        setMemoryBusy(false);
                      }
                    }}
                  >
                    <Trash2 size={12} /> Effacer la mémoire
                  </button>
                </div>
              </div>
            </details>
          )}
          {history.turns.length === 0 && !question && (
            <div className="welcome">
              <div className="hero-icon" style={{ padding: 0, overflow: "hidden" }}>
                <img
                  src="/logo_ilia_code.jpeg"
                  alt="ILIACode"
                  width={56}
                  height={56}
                  style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                />
              </div>
              <h1>What are we building?</h1>
              <p>
                Review code, trace failing tests, or explore the repository in
                English, French, Darija, or Arabic.
              </p>
              <div className="suggestions">
                {suggestions.slice(0, isExternal ? 1 : 3).map((s) => (
                  <button key={s.title} onClick={() => setPrompt(s.q)}>
                    <div className="suggestion-top">
                      <s.icon size={18} />
                      <ArrowUpRight size={15} />
                    </div>
                    <div>
                      <b>{s.title}</b>
                      <span>{s.desc}</span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {history.turns.map((t, i) => (
            <article key={i}>
              <div className="bubble" dir="auto">
                {t.question}
              </div>
              {answer(t.result, i, t.question)}
            </article>
          ))}

          {question && (
            <article>
              <div className="bubble" dir="auto">
                {question}
              </div>
              <div className="assistant-row">
                <div className="assistant-gutter">
                  <div className="gutter-emblem" style={{ padding: 0, overflow: "hidden" }}>
                    <img
                      src="/logo_ilia_code.jpeg"
                      alt="ILIACode"
                      width={28}
                      height={28}
                      style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
                    />
                  </div>
                </div>
                <div className="assistant-card">
                  <div className="byline">
                    <span style={{ color: "var(--ink)" }}>ILIACode</span>
                    {meta?.intent && (
                      <span className="badge accent">{meta.intent}</span>
                    )}
                    {meta?.model && <span className="badge">{meta.model}</span>}
                    {meta?.parameters && (
                      <span
                        className="params-pill"
                        title="Resolved decoding parameters"
                      >
                        temp {meta.parameters.temperature} · top-p{" "}
                        {meta.parameters.top_p} · max{" "}
                        {meta.parameters.max_tokens}
                      </span>
                    )}
                  </div>
                  {events.length > 0 && (
                    <div
                      className="stream-activity"
                      role="status"
                      aria-label="Agent activity"
                    >
                      {events.map((ev, i) => (
                        <span key={i} className="activity-pill">
                          <ToolIcon tool={ev} />
                          {ev.kind === "rag" && "RAG · "}
                          {ev.nom} · {ev.statut}
                          {ev.detail && " · " + ev.detail}
                        </span>
                      ))}
                    </div>
                  )}
                  {!live && !events.some((e) => e.kind === "warning") && (
                    <small>
                      Answer text will appear after security checks.
                    </small>
                  )}
                  <Markdown text={live} />
                  <span className="cursor-pulse" aria-hidden="true" />
                </div>
              </div>
            </article>
          )}
          <div ref={tail} />
        </div>

        <div className="compose">
          <div className="compose-inner">
            {isExternal && (
              <div className="external-banner">
                <span
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                  }}
                >
                  <ShieldAlert size={14} />
                  External API ({selectedModel}) — only synthetic fixture is
                  sent; secrets are masked.
                </span>
                <label className="opt-in-check">
                  <input
                    type="checkbox"
                    checked={allowFreeText}
                    onChange={(e) => setAllowFreeText(e.target.checked)}
                  />
                  Allow free-text
                </label>
              </div>
            )}

            {error && <p role="alert">{error}</p>}

            <div className="compose-meta-row">
              {!running && history.turns.length > 0 ? (
                <button
                  className="subtle"
                  onClick={() => send(history.turns.at(-1)!.question)}
                >
                  <RotateCcw size={13} />
                  Retry response
                </button>
              ) : (
                <span />
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void send(prompt);
              }}
            >
              <div className="compose-form-row">
                <div className="pill-input-wrap">
                  <textarea
                    aria-label="Message"
                    placeholder={
                      isExternal && !allowFreeText
                        ? "Pick a synthetic prompt above, or enable Allow free-text…"
                        : "Ask ILIACode about your code…"
                    }
                    rows={1}
                    value={prompt}
                    maxLength={8000}
                    onChange={(e) => setPrompt(e.target.value)}
                    onKeyDown={(e) => {
                      if (
                        e.key === "Enter" &&
                        !e.shiftKey &&
                        !e.nativeEvent.isComposing
                      ) {
                        e.preventDefault();
                        void send(prompt);
                      }
                    }}
                  />
                  <div className="pill-controls">
                    <select
                      aria-label="Language"
                      value={lang}
                      onChange={(e) => setLang(e.target.value as Language)}
                    >
                      <option value="en">English</option>
                      <option value="fr">Français</option>
                      <option value="darija">Darija</option>
                      <option value="ar">العربية</option>
                    </select>
                    <select
                      aria-label="Intent"
                      value={intent}
                      onChange={(e) => setIntent(e.target.value)}
                    >
                      <option value="">Auto intent</option>
                      {["fonction", "tests", "explication", "agent_outil"].map(
                        (i) => (
                          <option key={i} value={i}>
                            {i}
                          </option>
                        ),
                      )}
                    </select>
                  </div>
                </div>

                {running ? (
                  <button
                    type="button"
                    className="send stop"
                    aria-label="Stop generation"
                    title="Stop generation"
                    onClick={(event) => {
                      event.preventDefault();
                      controller.current?.abort();
                    }}
                  >
                    <Square size={15} fill="currentColor" />
                  </button>
                ) : (
                  <button
                    className="send"
                    aria-label="Send message"
                    title="Send message"
                    disabled={!prompt.trim()}
                  >
                    <ArrowUp size={19} />
                  </button>
                )}
              </div>
            </form>
          </div>
        </div>
      </section>
      {selection && (
        <SourceViewer
          key={selection.refs[selection.index]}
          selection={selection}
          select={select}
          role={role}
          sid={history.id}
          open={open}
        />
      )}
    </div>
  );
}
