// «Хто тренується?» — ім'я без пароля (POST /api/users): з ним сесії йдуть в історію, а план
// і прогрес порівнюються з минулими тренуваннями цієї людини.

import { useState, type FormEvent } from "react";

import { loginByName } from "../api/coach";
import { getCurrentUser, setCurrentUser, type CurrentUser } from "../user";
import { Alert, Button } from "./ui";

export default function UserCard() {
  const [user, setUser] = useState<CurrentUser | null>(() => getCurrentUser());
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await loginByName(name.trim());
      const next = { id: created.id, name: created.name };
      setCurrentUser(next);
      setUser(next);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (user) {
    return (
      <section className="card user-card" aria-label="Хто тренується">
        <span>
          <span className="muted small">Тренується</span>
          <br />
          <strong>{user.name}</strong>
        </span>
        <Button
          kind="ghost"
          size="sm"
          onClick={() => {
            setCurrentUser(null);
            setUser(null);
          }}
        >
          Змінити
        </Button>
      </section>
    );
  }
  return (
    <form className="card stack-sm" onSubmit={submit} aria-labelledby="who-trains">
      <h2 id="who-trains" className="section-title">Хто тренується?</h2>
      <p className="muted small">Ім'я потрібне, щоб зберігати історію й порівнювати тренування. Без пароля.</p>
      <input
        className="user-input"
        value={name}
        onChange={(e) => setName(e.target.value)}
        placeholder="Твоє ім'я"
        maxLength={100}
        aria-label="Ім'я"
      />
      {error && (
        <Alert tone="error" title="Не вдалося" role="alert">
          {error}
        </Alert>
      )}
      <Button kind="primary" block type="submit" disabled={busy || !name.trim()}>
        Продовжити
      </Button>
    </form>
  );
}
