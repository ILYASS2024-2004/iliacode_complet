"use client";
import { useEffect, useState } from "react";
import Editor, { DiffEditor, loader } from "@monaco-editor/react";
import {
  FolderOpen,
  FileCode2,
  Play,
  X,
  Copy,
  Check,
  Save,
  GitPullRequest,
  ShieldCheck,
} from "lucide-react";
import { workspace, type Source, type Role, type Diff } from "../api";

loader.config({ paths: { vs: "/monaco/vs" } });

export type Target = { path: string; line: number; diff?: Diff };

export function Repository({
  role,
  sid,
  target,
  editable,
  mode,
}: {
  editable: boolean;
  mode: "mock" | "api_demo" | "sovereign";
  role: Role;
  sid: string;
  target: Target | null;
}) {
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [paths, setPaths] = useState<string[]>([]),
    [tabs, setTabs] = useState<Source[]>([]),
    [active, setActive] = useState(""),
    [line, setLine] = useState(1),
    [diff, setDiff] = useState<Diff | null>(null),
    [output, setOutput] = useState(""),
    [testStatus, setTestStatus] = useState<"idle" | "pass" | "fail" | "custom">(
      "idle",
    ),
    [copied, setCopied] = useState(false),
    [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    const api = workspace(role, sid);
    (async () => {
      const items = await api.tree();
      if (!alive) return;
      setPaths(items);
      const p =
        target?.path ||
        items.find(
          (x) => x.endsWith("validation.py") && !x.startsWith("tests"),
        ) ||
        items[0];
      if (!p) return;
      const file = await api.file(p);
      if (alive) {
        setTabs([file]);
        setActive(p);
        setLine(target?.line || 1);
        setDiff(target?.diff || null);
      }
    })().catch((e) => alive && setError(String(e)));
    return () => {
      alive = false;
    };
  }, [role, sid, target]);

  async function open(p: string) {
    setError("");
    try {
      const f = await workspace(role, sid).file(p);
      setTabs((t) => [...t.filter((x) => x.path !== p), f]);
      setActive(p);
      setDiff(null);
      setLine(1);
    } catch (e) {
      setError(String(e));
    }
  }

  async function apply() {
    if (
      !window.confirm(
        "Apply this correction to the conversation’s demo repository?",
      )
    )
      return;
    setError("");
    try {
      await workspace(role, sid).apply();
      await open(active);
      setOutput("Correction applied. Run pytest to verify the fixture.");
      setTestStatus("idle");
    } catch (e) {
      setError(String(e));
    }
  }

  async function save() {
    const tab = tabs.find((t) => t.path === active);
    if (!tab || !window.confirm("Save edits to this conversation’s repository?"))
      return;
    setError("");
    try {
      await workspace(role, sid).edit(active, tab.content, draft[active]);
      setDraft((d) => {
        const next = { ...d };
        delete next[active];
        return next;
      });
      await open(active);
      setOutput("File saved to this conversation’s overlay.");
      setTestStatus("custom");
    } catch (e) {
      setError(String(e));
    }
  }

  async function copyFile() {
    const tab = tabs.find((t) => t.path === active);
    if (!tab) return;
    try {
      await navigator.clipboard.writeText(draft[active] ?? tab.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard unavailable
    }
  }

  async function runPytest() {
    setError("");
    try {
      const r = await workspace(role, sid).tests();
      setOutput((r.simulated ? "Simulated · " : "") + r.output);
      setTestStatus(
        r.passed === true ? "pass" : r.passed === false ? "fail" : "custom",
      );
    } catch (e) {
      setError(String(e));
    }
  }

  const current = tabs.find((t) => t.path === active);
  const isDirty =
    !!current &&
    draft[active] !== undefined &&
    draft[active] !== current.content;
  const folders = Array.from(new Set(paths.map((p) => p.split("/")[0])));

  return (
    <section className="content">
      <div className="page-head">
        <div>
          <h1>Repository</h1>
          <p>
            {mode === "sovereign"
              ? "ACL-filtered repository connected to B3."
              : "Synthetic fixture repository isolated per conversation."}
          </p>
        </div>
        <span className="badge ok">
          <ShieldCheck size={13} />
          ACL enforced ({role})
        </span>
      </div>

      {error && (
        <p role="alert" style={{ marginBottom: 12 }}>
          {error}
        </p>
      )}

      <div className="ide">
        <aside>
          <h3>
            <span>Explorer</span>
            <span className="badge">{paths.length}</span>
          </h3>
          {folders.map((folder) => (
            <details open key={folder}>
              <summary>
                <FolderOpen size={14} /> {folder}
              </summary>
              {paths
                .filter((p) => p.startsWith(folder + "/"))
                .map((p) => (
                  <button
                    className={p === active ? "selected" : ""}
                    key={p}
                    onClick={() => open(p)}
                  >
                    <FileCode2 size={13} />
                    {p.slice(folder.length + 1)}
                  </button>
                ))}
            </details>
          ))}
        </aside>

        <div className="edit">
          <div className="tabs">
            {tabs.map((t) => {
              const dirty =
                draft[t.path] !== undefined && draft[t.path] !== t.content;
              return (
                <div
                  key={t.path}
                  className={"tab-item" + (active === t.path ? " active" : "")}
                >
                  <button
                    className={active === t.path ? "selected" : ""}
                    style={{ background: "transparent" }}
                    onClick={() => {
                      setActive(t.path);
                      setDiff(null);
                    }}
                  >
                    {t.path.split("/").at(-1)}
                    {dirty ? " •" : ""}
                  </button>
                  <button
                    aria-label={"Close " + t.path}
                    onClick={() => {
                      const rest = tabs.filter((x) => x !== t);
                      setTabs(rest);
                      if (active === t.path) {
                        setActive(rest.at(-1)?.path || "");
                        setDiff(null);
                      }
                    }}
                  >
                    <X size={12} />
                  </button>
                </div>
              );
            })}
          </div>

          <div className="editor-toolbar">
            <span>
              {diff
                ? `Diff review · ${diff.path}`
                : current
                  ? `${current.path} · line ${line}`
                  : "Select a file"}
            </span>
            <div className="actions">
              {current && !diff && (
                <button className="chip-btn" onClick={copyFile}>
                  {copied ? <Check size={13} /> : <Copy size={13} />}
                  {copied ? "Copied" : "Copy"}
                </button>
              )}
              {diff && (
                <>
                  <button className="chip-btn" onClick={() => setDiff(null)}>
                    Close diff
                  </button>
                  <button
                    className="primary"
                    disabled={
                      !["admin", "dev"].includes(role) ||
                      mode !== "mock" ||
                      current?.content === diff.proposed
                    }
                    onClick={apply}
                  >
                    <GitPullRequest size={14} />
                    Apply correction
                  </button>
                </>
              )}
              {editable && isDirty && !diff && (
                <button className="primary" onClick={save}>
                  <Save size={14} />
                  Save edits
                </button>
              )}
            </div>
          </div>

          {diff ? (
            <DiffEditor
              keepCurrentOriginalModel
              keepCurrentModifiedModel
              onMount={(editor) => {
                const models = editor.getModel();
                editor.onDidDispose(() =>
                  queueMicrotask(() => {
                    models?.original.dispose();
                    models?.modified.dispose();
                  }),
                );
              }}
              height="44vh"
              language="python"
              original={current?.content}
              modified={diff.proposed}
              options={{
                readOnly: true,
                automaticLayout: true,
                minimap: { enabled: false },
                fontSize: 13.5,
              }}
            />
          ) : current ? (
            <Editor
              key={active + line}
              height="46vh"
              language={
                active.endsWith(".py")
                  ? "python"
                  : active.endsWith(".json")
                    ? "json"
                    : "markdown"
              }
              value={draft[active] ?? current.content}
              onChange={(v) => {
                if (v !== undefined) setDraft((d) => ({ ...d, [active]: v }));
              }}
              onMount={(e) => {
                e.setPosition({ lineNumber: line, column: 1 });
                e.revealLineInCenter(line);
              }}
              options={{
                readOnly: !editable,
                automaticLayout: true,
                minimap: { enabled: false },
                fontSize: 13.5,
                scrollBeyondLastLine: false,
              }}
            />
          ) : (
            <div style={{ padding: 24 }}>
              <p>Select a file from the Explorer to inspect it.</p>
            </div>
          )}
        </div>
      </div>

      <div className="testbar">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <h3>Pytest results</h3>
          {testStatus === "pass" && <span className="badge ok">PASSED</span>}
          {testStatus === "fail" && <span className="badge danger">FAILED</span>}
          {testStatus === "custom" && <span className="badge warn">Custom</span>}
        </div>
        <button className="primary" onClick={runPytest}>
          <Play size={14} />
          Run pytest
        </button>
      </div>
      <pre
        className={
          "output" +
          (testStatus === "pass"
            ? " passed"
            : testStatus === "fail"
              ? " failed"
              : "")
        }
      >
        {output || "Run the validation test to view its result."}
      </pre>
    </section>
  );
}
