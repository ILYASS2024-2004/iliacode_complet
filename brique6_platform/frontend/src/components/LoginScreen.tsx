"use client";
import { useState, type FormEvent } from "react";
import { Lock, LogIn } from "lucide-react";
import { workspace, type AuthUser } from "../api";

export function LoginScreen({
  onLoggedIn,
}: {
  onLoggedIn: (user: AuthUser) => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!email.trim() || !password) return;
    setLoading(true);
    setError("");
    try {
      const res = await workspace("dev").authLogin(email.trim(), password);
      onLoggedIn(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="boot" style={{ padding: 24 }}>
      <div
        className="card"
        style={{
          width: "100%",
          maxWidth: 400,
          textAlign: "left",
          padding: 28,
        }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 10,
            marginBottom: 22,
          }}
        >
          <img
            src="/logo_ilia_code.jpeg"
            alt="ILIACode"
            width={72}
            height={72}
            style={{
              borderRadius: 16,
              objectFit: "cover",
              border: "1px solid var(--border)",
            }}
          />
          <h1 style={{ margin: 0, fontSize: 22 }}>Connexion ILIACode</h1>
          <p
            style={{
              margin: 0,
              fontSize: 13,
              color: "var(--muted)",
              textAlign: "center",
            }}
          >
            Plateforme souveraine · Accès réservé aux comptes créés par
            l&apos;administrateur.
          </p>
        </div>

        <form className="user-form" onSubmit={submit}>
          <label>
            Email
            <input
              className="setting-select"
              type="email"
              required
              autoFocus
              autoComplete="username"
              placeholder="admin@iliacode.ma"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Mot de passe
            <input
              className="setting-select"
              type="password"
              required
              autoComplete="current-password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>

          {error && (
            <p
              role="alert"
              style={{
                margin: "2px 0 4px",
                fontSize: 13,
                color: "var(--danger, #c62828)",
              }}
            >
              {error}
            </p>
          )}

          <button
            type="submit"
            className="primary"
            disabled={loading || !email.trim() || !password}
            style={{ width: "100%", justifyContent: "center", marginTop: 6 }}
          >
            <LogIn size={15} />
            {loading ? "Connexion…" : "Se connecter"}
          </button>
        </form>

        <div
          style={{
            marginTop: 18,
            paddingTop: 14,
            borderTop: "1px solid var(--border)",
            display: "flex",
            alignItems: "center",
            gap: 8,
            fontSize: 12,
            color: "var(--muted)",
          }}
        >
          <Lock size={13} />
          <span>Session sécurisée · RBAC imposé côté serveur</span>
        </div>
      </div>
    </div>
  );
}
