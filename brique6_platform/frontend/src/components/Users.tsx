"use client";
import { useEffect, useState, type FormEvent } from "react";
import { Trash2, UserPlus, Users as UsersIcon } from "lucide-react";
import { workspace, roles, type Role, type User } from "../api";

const api = workspace("admin");
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** Admin-only user list. Rendered by Settings when the current role is admin. */
export function Users({
  currentUserId,
  authMode = "local",
}: {
  currentUserId?: string;
  authMode?: string;
}) {
  const [users, setUsers] = useState<User[] | null>(null),
    [adding, setAdding] = useState(false),
    [name, setName] = useState(""),
    [email, setEmail] = useState(""),
    [userRole, setUserRole] = useState<Role>("dev"),
    [password, setPassword] = useState(""),
    [saving, setSaving] = useState(false),
    [error, setError] = useState("");

  const passwordRequired = authMode === "users";

  useEffect(() => {
    let active = true;
    api
      .users()
      .then((rows) => active && setUsers(rows))
      .catch((e) => active && setError(message(e)));
    return () => {
      active = false;
    };
  }, []);

  function close() {
    setAdding(false);
    setName("");
    setEmail("");
    setUserRole("dev");
    setPassword("");
    setError("");
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const user = await api.addUser(
        name.trim(),
        email.trim(),
        userRole,
        password || undefined,
      );
      setUsers((rows) => [user, ...(rows ?? [])]);
      close();
    } catch (e) {
      setError(message(e));
    } finally {
      setSaving(false);
    }
  }

  async function removeUser(u: User) {
    if (!window.confirm(`Supprimer le profil ${u.name} (${u.email}) ?`)) return;
    setError("");
    try {
      await api.deleteUser(u.id);
      setUsers((rows) => (rows ?? []).filter((x) => x.id !== u.id));
    } catch (e) {
      setError(message(e));
    }
  }

  return (
    <div className="card">
      <div className="param-card-head">
        <h2>
          <UsersIcon size={16} /> Gestion des profils (Admin)
        </h2>
        {!adding && (
          <button
            type="button"
            className="primary"
            onClick={() => setAdding(true)}
          >
            <UserPlus size={14} />
            Créer un profil
          </button>
        )}
      </div>

      {adding && (
        <form className="user-form" onSubmit={submit}>
          <label>
            Nom complet
            <input
              className="setting-select"
              required
              autoFocus
              maxLength={100}
              placeholder="ex: Salma Bennani"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </label>
          <label>
            Email
            <input
              className="setting-select"
              type="email"
              required
              maxLength={254}
              placeholder="salma@iliacode.ma"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Rôle RBAC
            <select
              className="setting-select"
              value={userRole}
              onChange={(e) => setUserRole(e.target.value as Role)}
            >
              {Object.entries(roles).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Mot de passe {passwordRequired ? "(min. 6 caractères)" : "(optionnel)"}
            <input
              className="setting-select"
              type="password"
              required={passwordRequired}
              minLength={passwordRequired ? 6 : undefined}
              maxLength={128}
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <div className="user-form-actions">
            <button
              type="submit"
              className="primary"
              disabled={
                saving ||
                !name.trim() ||
                !email.trim() ||
                (passwordRequired && password.length < 6)
              }
            >
              {saving ? "Création…" : "Créer le compte"}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={saving}
              onClick={close}
            >
              Annuler
            </button>
          </div>
        </form>
      )}

      {error && (
        <p role="alert" style={{ marginBottom: 12 }}>
          {error}
        </p>
      )}

      {users?.map((u) => (
        <div className="pair" key={u.id}>
          <span className="user-id">
            <b>{u.name}</b>
            <small>{u.email}</small>
          </span>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <span className="badge">{roles[u.role]}</span>
            {u.id !== currentUserId && (
              <button
                type="button"
                className="secondary"
                title={`Supprimer ${u.name}`}
                aria-label={`Supprimer ${u.name}`}
                onClick={() => removeUser(u)}
                style={{ padding: "4px 7px" }}
              >
                <Trash2 size={13} />
              </button>
            )}
          </div>
        </div>
      ))}
      {users?.length === 0 && <p>Aucun utilisateur pour le moment.</p>}
    </div>
  );
}
