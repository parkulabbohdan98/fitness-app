// Вхід і реєстрація: логін і пароль (POST /api/auth/*, cookie-сесія). З ними сесії йдуть в історію,
// а план і прогрес порівнюються з минулими тренуваннями. Історію бачить лише сам користувач.

import { useEffect, useRef, useState, type FormEvent } from "react";

import { loginUser, logoutUser, registerUser, syncCurrentUser } from "../api/auth";
import { getCurrentUser, onCurrentUserChange, type CurrentUser } from "../user";
import { Alert, Button } from "./ui";

type Mode = "login" | "register";

export default function UserCard({ onChange }: { onChange?: (user: CurrentUser | null) => void }) {
  const [user, setUser] = useState<CurrentUser | null>(() => getCurrentUser());
  const [mode, setMode] = useState<Mode>("login");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // Хто показаний на картці зараз — для порівняння в обробниках подій, що створені один раз
  const shownId = useRef(user?.id);

  function apply(next: CurrentUser | null) {
    shownId.current = next?.id;
    setUser(next);
    onChange?.(next);
  }

  // Кеш у localStorage міг застаріти (сесія протухла, вийшли на іншій вкладці) — звіряємо з сервером
  // при першому показі й щоразу, коли вкладка знову стає видимою
  useEffect(() => {
    let cancelled = false;
    const sync = () => {
      syncCurrentUser().then((actual) => {
        if (!cancelled && actual?.id !== shownId.current) apply(actual);
      });
    };
    const onVisible = () => {
      if (document.visibilityState === "visible") sync();
    };
    sync();
    document.addEventListener("visibilitychange", onVisible);
    // Вхід чи вихід в іншій вкладці того ж браузера — одразу, без запиту
    const unsubscribe = onCurrentUserChange(apply);
    return () => {
      cancelled = true;
      document.removeEventListener("visibilitychange", onVisible);
      unsubscribe();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- підписка одна на весь показ картки
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!login.trim() || !password) return;
    setBusy(true);
    setError(null);
    try {
      const signIn = mode === "login" ? loginUser : registerUser;
      apply(await signIn(login.trim(), password));
      setPassword("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    await logoutUser();
    apply(null);
  }

  if (user) {
    return (
      <section className="card user-card" aria-label="Хто тренується">
        <span className="user-card-who">
          <span className="muted small">Тренується</span>
          <br />
          <strong title={user.name}>{user.name}</strong>
        </span>
        <Button kind="ghost" size="sm" onClick={() => void logout()}>
          Вийти
        </Button>
      </section>
    );
  }
  const isLogin = mode === "login";
  return (
    <form className="card stack-sm" onSubmit={submit} aria-labelledby="who-trains">
      <h2 id="who-trains" className="section-title">{isLogin ? "Увійди" : "Реєстрація"}</h2>
      <p className="muted small">
        Щоб зберігати історію й порівнювати тренування.
      </p>
      <input
        className="user-input"
        value={login}
        onChange={(e) => setLogin(e.target.value)}
        placeholder="Логін"
        autoComplete="username"
        maxLength={50}
        aria-label="Логін"
      />
      <input
        className="user-input"
        type="password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder={isLogin ? "Пароль" : "Пароль, від 8 символів"}
        autoComplete={isLogin ? "current-password" : "new-password"}
        maxLength={128}
        aria-label="Пароль"
      />
      {error && (
        <Alert tone="error" title="Не вдалося" role="alert">
          {error}
        </Alert>
      )}
      <Button kind="primary" block type="submit" disabled={busy || !login.trim() || !password}>
        {isLogin ? "Увійти" : "Зареєструватися"}
      </Button>
      <Button
        kind="ghost"
        size="sm"
        type="button"
        onClick={() => {
          setMode(isLogin ? "register" : "login");
          setError(null);
        }}
      >
        {isLogin ? "Немає акаунта? Зареєструватися" : "Вже є акаунт? Увійти"}
      </Button>
    </form>
  );
}
