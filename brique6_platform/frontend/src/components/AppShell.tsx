"use client";
import { useEffect, useState, useRef } from "react";
import { MotionConfig } from "framer-motion";
import {
  LayoutGrid,
  FolderCode,
  ChartColumn,
  ShieldCheck,
  Settings as SettingsIcon,
  Plus,
  PanelRight,
  ChevronRight,
  ChevronLeft,
  Trash2,
  Pencil,
  Star,
  Sun,
  Moon,
  LogOut,
} from "lucide-react";
import {
  workspace,
  roles,
  type AuthUser,
  type Role,
  type Page,
  type Session,
  type History,
  type Status,
  type Diff,
} from "../api";
import { ChatWorkspace } from "./ChatWorkspace";
import { Repository, type Target } from "./Repository";
import { Observatory } from "./Observatory";
import { Settings } from "./Settings";
import { LoginScreen } from "./LoginScreen";

const items = [
  { name: "Chat", icon: LayoutGrid },
  { name: "Repository", icon: FolderCode },
  { name: "Evaluation", icon: ChartColumn },
  { name: "Security", icon: ShieldCheck },
  { name: "Settings", icon: SettingsIcon },
] as const;

export function AppShell() {
  const [role, setRole] = useState<Role>("dev"),
    // Kept here because Shell remounts when the role changes
    [page, setPage] = useState<Page>("Chat"),
    [status, setStatus] = useState<Status | null>(null),
    [authMode, setAuthMode] = useState<string>("local"),
    [currentUser, setCurrentUser] = useState<AuthUser | null>(null),
    [authChecked, setAuthChecked] = useState(false),
    [attempt, setAttempt] = useState(0),
    [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const api = workspace("dev");
    api
      .authMe()
      .then(async (auth) => {
        if (!active) return;
        setAuthMode(auth.auth_mode);
        if (auth.auth_mode === "users") {
          if (auth.authenticated && auth.user) {
            setCurrentUser(auth.user);
            setRole(auth.user.role);
            const s = await api.status();
            if (active) setStatus(s);
          } else {
            setCurrentUser(null);
            setStatus(null);
          }
          if (active) setAuthChecked(true);
          return;
        }
        await api.identity();
        const s = await api.status();
        if (active) {
          setCurrentUser(null);
          setStatus(s);
          setAuthChecked(true);
        }
      })
      .catch((e) => {
        if (active) {
          setError(String(e));
          setAuthChecked(true);
        }
      });
    return () => {
      active = false;
    };
  }, [attempt]);

  async function handleLoggedIn(user: AuthUser) {
    setCurrentUser(user);
    setRole(user.role);
    setPage("Chat");
    setError("");
    try {
      const s = await workspace(user.role).status();
      setStatus(s);
    } catch (e) {
      setError(String(e));
    }
  }

  async function handleLogout() {
    try {
      await workspace(role).authLogout();
    } catch {
      // Ignore network errors during logout
    }
    setCurrentUser(null);
    setStatus(null);
    setPage("Chat");
  }

  if (authChecked && authMode === "users" && !currentUser) {
    return <LoginScreen onLoggedIn={handleLoggedIn} />;
  }

  if (!status)
    return (
      <div className="boot">
        <div className="hero-icon" style={{ padding: 0, overflow: "hidden" }}>
          <img
            src="/logo_ilia_code.jpeg"
            alt="ILIACode"
            width={56}
            height={56}
            style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }}
          />
        </div>
        <h1>ILIACode</h1>
        <p>{error || "Connecting to your workspace…"}</p>
        {error && (
          <button
            className="primary"
            onClick={() => {
              setError("");
              setAttempt((v) => v + 1);
            }}
          >
            Reconnect
          </button>
        )}
      </div>
    );

  return (
    <MotionConfig reducedMotion="user">
      <Shell
        key={`${role}-${currentUser?.id ?? "local"}`}
        role={role}
        setRole={setRole}
        page={page}
        setPage={setPage}
        status={status}
        authMode={authMode}
        currentUser={currentUser}
        onLogout={handleLogout}
        onRefreshStatus={() =>
          workspace(role)
            .status()
            .then(setStatus)
            .catch(() => undefined)
        }
      />
    </MotionConfig>
  );
}

function readTheme(): "light" | "dark" {
  if (typeof window === "undefined") return "light";
  try {
    const saved = window.localStorage.getItem("iliacode.theme");
    return saved === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

function readSaved(role: Role): string[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem("iliacode.saved." + role);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === "string") : [];
  } catch {
    return [];
  }
}

function Shell({
  role,
  setRole,
  page,
  setPage,
  status,
  authMode,
  currentUser,
  onLogout,
  onRefreshStatus,
}: {
  role: Role;
  setRole: (r: Role) => void;
  page: Page;
  setPage: (p: Page) => void;
  status: Status;
  authMode: string;
  currentUser: AuthUser | null;
  onLogout: () => void;
  onRefreshStatus: () => void;
}) {
  const [sessions, setSessions] = useState<Session[]>([]),
    [history, setHistory] = useState<History | null>(null),
    [target, setTarget] = useState<Target | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [sidebar, setSidebar] = useState(false),
    [contextOpen, setContextOpen] = useState(true),
    [loading, setLoading] = useState(true),
    [histTab, setHistTab] = useState<"recent" | "saved">("recent"),
    [savedIds, setSavedIds] = useState<string[]>(() => readSaved(role)),
    [theme, setTheme] = useState<"light" | "dark">(readTheme),
    [selectedModel, setSelectedModel] = useState(
      status.model || (status.mode === "api_demo" ? "deepseek-flash" : "mock-simulator"),
    );

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      window.localStorage.setItem("iliacode.theme", theme);
    } catch {
      // Ignore storage quota errors
    }
  }, [theme]);

  const sequence = useRef(0);

  async function select(id: string) {
    const seq = ++sequence.current;
    setLoading(true);
    try {
      const h = await workspace(role, id).history();
      if (sequence.current === seq) {
        setHistory(h);
        setTarget(null);
        setSidebar(false);
      }
    } finally {
      if (sequence.current === seq) setLoading(false);
    }
  }

  async function load(create = false) {
    const api = workspace(role);
    let rows = await api.sessions();
    if (create || !rows.length) {
      const row = await api.create();
      rows = [row, ...rows];
    }
    setSessions(rows);
    await select(rows[0].id);
  }

  useEffect(() => {
    let active = true;
    const api = workspace(role);
    (async () => {
      let rows = await api.sessions();
      if (!active) return;
      if (!rows.length) rows = [await api.create()];
      if (active) {
        setSessions(rows);
        await select(rows[0].id);
      }
    })().catch((e) => active && setError(String(e)));
    return () => {
      active = false;
      sequence.current++;
    };
  }, [role]);

  function toggleSaved(id: string) {
    setSavedIds((prev) => {
      const next = prev.includes(id)
        ? prev.filter((x) => x !== id)
        : [id, ...prev];
      try {
        window.localStorage.setItem(
          "iliacode.saved." + role,
          JSON.stringify(next),
        );
      } catch {
        // Ignore storage quota errors
      }
      return next;
    });
  }

  function act(fn: () => Promise<void>) {
    setError("");
    void fn().catch((e) => setError(String(e)));
  }

  const api = workspace(role, history?.id);
  async function refresh() {
    const h = await api.history();
    setHistory(h);
  }

  function navigate(p: Page) {
    setPage(p);
    setSidebar(false);
  }

  function newConversation() {
    act(async () => {
      await load(true);
      navigate("Chat");
    });
  }

  function open(path: string, line: number, diff?: Diff) {
    setTarget({ path, line, diff });
    navigate("Repository");
  }

  const lock = busy || loading;
  const visibleSessions =
    histTab === "saved"
      ? sessions.filter((s) => savedIds.includes(s.id))
      : sessions;

  const modeClass =
    status.mode === "api_demo"
      ? "external"
      : status.mode === "sovereign"
        ? "sovereign"
        : "";
  const modeLabel =
    status.mode === "mock"
      ? "Local simulator"
      : status.mode === "api_demo"
        ? "External · DeepSeek"
        : "Sovereign";

  return (
    <div className={"shell" + (contextOpen ? "" : " context-closed")}>
      {contextOpen && (
        <aside className="context" aria-label="Workspace context">
          <div className="sidebar-section">
            <div className="sidebar-title-row">
              <div className="sidebar-title">Conversations</div>
              <button
                type="button"
                className="new-chat"
                title="New conversation"
                aria-label="New conversation"
                disabled={lock}
                onClick={newConversation}
              >
                <Plus size={18} />
              </button>
            </div>
            <div className="segmented" role="tablist" aria-label="Conversation filter">
              <button
                type="button"
                role="tab"
                aria-selected={histTab === "recent"}
                className={histTab === "recent" ? "active" : ""}
                onClick={() => setHistTab("recent")}
              >
                Recent
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={histTab === "saved"}
                className={histTab === "saved" ? "active" : ""}
                onClick={() => setHistTab("saved")}
              >
                Saved
              </button>
            </div>

            <div className="history">
              {visibleSessions.length ? (
                visibleSessions.map((s) => {
                  const isSaved = savedIds.includes(s.id);
                  return (
                    <div
                      key={s.id}
                      className={
                        "history-row" + (s.id === history?.id ? " chosen" : "")
                      }
                    >
                      <button
                        disabled={lock}
                        className="hist-btn"
                        title={s.title}
                        onClick={() =>
                          act(async () => {
                            await select(s.id);
                            navigate("Chat");
                          })
                        }
                      >
                        {s.title}
                      </button>
                      <button
                        type="button"
                        className={"star-btn" + (isSaved ? " saved" : "")}
                        aria-label={isSaved ? "Unsave conversation" : "Save conversation"}
                        title={isSaved ? "Remove from Saved" : "Save conversation"}
                        onClick={() => toggleSaved(s.id)}
                      >
                        <Star
                          size={13}
                          fill={isSaved ? "currentColor" : "none"}
                        />
                      </button>
                    </div>
                  );
                })
              ) : (
                <p style={{ fontSize: 12, padding: "6px 8px" }}>
                  No saved conversations yet. Star one to pin it here.
                </p>
              )}
            </div>

            {history && (
              <div className="actions">
                <button
                  disabled={lock}
                  onClick={() =>
                    act(async () => {
                      const title = window
                        .prompt("Conversation title", history.title)
                        ?.trim();
                      if (title) {
                        await api.rename(title);
                        setSessions(await api.sessions());
                        await refresh();
                      }
                    })
                  }
                >
                  <Pencil size={12} />
                  Rename
                </button>
                <button
                  disabled={lock}
                  onClick={() =>
                    act(async () => {
                      if (
                        window.confirm(
                          "Delete this conversation and its history?",
                        )
                      ) {
                        await api.remove();
                        await load();
                      }
                    })
                  }
                >
                  <Trash2 size={12} />
                  Delete
                </button>
              </div>
            )}
          </div>

          <div className="contextfoot">
            <ShieldCheck size={14} />
            {status.mode === "mock"
              ? "Local simulation · offline ready"
              : status.mode === "api_demo"
                ? "External API · no real org files"
                : "Sovereign B1–B5 pipeline"}
          </div>
        </aside>
      )}

      <main>
        <header>
          <div className="header-left">
            <button
              className="circle-btn desktop-only"
              aria-label={
                contextOpen ? "Collapse sidebar" : "Expand sidebar"
              }
              title={contextOpen ? "Collapse sidebar" : "Expand sidebar"}
              onClick={() => setContextOpen((v) => !v)}
            >
              {contextOpen ? (
                <ChevronLeft size={16} />
              ) : (
                <ChevronRight size={16} />
              )}
            </button>
            {/* Stand-in for the sidebar button when the sidebar is collapsed or below the page */}
            <button
              type="button"
              className={"circle-btn" + (contextOpen ? " mobile" : "")}
              title="New conversation"
              aria-label="New conversation"
              disabled={lock}
              onClick={newConversation}
            >
              <Plus size={16} />
            </button>
            <span className={"mode-pill " + modeClass}>{modeLabel}</span>
          </div>

          <div className="header-brand">
            <img
              src="/logo_ilia_code.jpeg"
              alt="ILIACode"
              width={26}
              height={26}
              style={{
                borderRadius: 6,
                objectFit: "cover",
                border: "1px solid var(--border)",
              }}
            />
            <span>
              ILIA<span style={{ fontWeight: 420, color: "var(--muted)" }}>Code</span>
            </span>
          </div>

          <div className="header-right">
            {authMode === "users" && currentUser && (
              <button
                type="button"
                className="circle-btn"
                title={`Déconnexion (${currentUser.name})`}
                aria-label="Déconnexion"
                onClick={onLogout}
              >
                <LogOut size={15} />
              </button>
            )}
            <button
              type="button"
              className="circle-btn"
              aria-label={
                theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
              }
              title={
                theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
              }
              onClick={() =>
                setTheme((t) => (t === "dark" ? "light" : "dark"))
              }
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
            <button
              className="circle-btn mobile"
              aria-label="Toggle navigation"
              onClick={() => setSidebar(!sidebar)}
            >
              <PanelRight size={17} />
            </button>
          </div>
        </header>

        {error && (
          <div style={{ padding: "0 18px 8px" }}>
            <div className="notice" role="alert">
              <span>{error}</span>
              <button
                className="secondary"
                onClick={() => act(() => load())}
              >
                Reload workspace
              </button>
            </div>
          </div>
        )}

        {history && !loading ? (
          page === "Chat" ? (
            <ChatWorkspace
              key={history.id}
              history={history}
              status={status}
              role={role}
              selectedModel={selectedModel}
              refresh={async () => {
                await refresh();
                setSessions(await api.sessions());
              }}
              busy={setBusy}
              open={open}
            />
          ) : page === "Repository" ? (
            <Repository
              editable={
                status.mode === "mock" && ["dev", "admin"].includes(role)
              }
              mode={status.mode}
              key={history.id}
              role={role}
              sid={history.id}
              target={target}
            />
          ) : page === "Settings" ? (
            <Settings
              role={role}
              onSelectRole={setRole}
              busy={busy}
              status={status}
              selectedModel={selectedModel}
              onSelectModel={setSelectedModel}
              onRefreshStatus={onRefreshStatus}
              authMode={authMode}
              currentUser={currentUser}
              onLogout={onLogout}
            />
          ) : (
            <Observatory key={page} page={page} role={role} status={status} />
          )
        ) : (
          <div className="content">Loading conversation…</div>
        )}
      </main>

      <aside className={"rail " + (sidebar ? "shown" : "")}>
        <nav aria-label="Workspace navigation">
          {items.map((i) => (
            <button
              disabled={lock}
              title={i.name}
              aria-label={i.name}
              className={page === i.name ? "active" : ""}
              key={i.name}
              onClick={() => navigate(i.name)}
            >
              <i.icon size={19} />
              <span className="nav-label">{i.name}</span>
            </button>
          ))}
        </nav>

        <button
          className="rail-avatar"
          title={
            currentUser
              ? `${currentUser.name} (${roles[role]}) · Settings`
              : `Role: ${roles[role]} · Open Settings`
          }
          aria-label={`Current role ${roles[role]}`}
          onClick={() => navigate("Settings")}
        >
          {(currentUser?.name || roles[role]).slice(0, 2).toUpperCase()}
        </button>
      </aside>
    </div>
  );
}
