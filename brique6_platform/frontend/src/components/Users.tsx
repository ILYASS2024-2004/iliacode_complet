"use client";
import { useEffect, useState, type FormEvent } from "react";
import { UserPlus, Users as UsersIcon } from "lucide-react";
import { workspace, roles, type User } from "../api";

const api = workspace("admin");
const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

/** Admin-only user list. Rendered by Settings when the current role is admin. */
export function Users() {
  const [users, setUsers] = useState<User[] | null>(null),
    [adding, setAdding] = useState(false),
    [name, setName] = useState(""),
    [email, setEmail] = useState(""),
    [saving, setSaving] = useState(false),
    [error, setError] = useState("");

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
    setError("");
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const user = await api.addUser(name.trim(), email.trim());
      setUsers((rows) => [user, ...(rows ?? [])]);
      close();
    } catch (e) {
      setError(message(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="card">
      <div className="param-card-head">
        <h2>
          <UsersIcon size={16} /> Users
        </h2>
        {!adding && (
          <button
            type="button"
            className="primary"
            onClick={() => setAdding(true)}
          >
            <UserPlus size={14} />
            Add user
          </button>
        )}
      </div>

      {adding && (
        <form className="user-form" onSubmit={submit}>
          <label>
            Name
            <input
              className="setting-select"
              required
              autoFocus
              maxLength={100}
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
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <div className="user-form-actions">
            <button
              type="submit"
              className="primary"
              disabled={saving || !name.trim() || !email.trim()}
            >
              {saving ? "Adding…" : "Add developer"}
            </button>
            <button
              type="button"
              className="secondary"
              disabled={saving}
              onClick={close}
            >
              Cancel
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
          <span className="badge">{roles[u.role]}</span>
        </div>
      ))}
      {users?.length === 0 && <p>No users yet.</p>}
    </div>
  );
}
