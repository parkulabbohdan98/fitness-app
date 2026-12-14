// Історія аналізів: фільтр за вправою, групи по днях, статус кожного аналізу.

import { Camera, Film, History, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { ApiError, EXERCISES, EXERCISE_NAMES, listAnalyses, type Exercise, type HistoryItem } from "../api";
import UserCard from "../components/UserCard";
import { Alert, Button, ButtonLink, Chip, IconCircle, Tag, type Tone } from "../components/ui";
import { TopHeader } from "../components/ui/layout";
import { clock, dayLabel, localDayKey } from "../lib/format";
import { getCurrentUser, onCurrentUserChange, setCurrentUser, type CurrentUser } from "../user";

function target(item: HistoryItem) {
  return item.status === "processing" ? `/analyses/${item.id}` : `/review/${item.id}`;
}

function statusTag(item: HistoryItem): [Tone, string] {
  if (item.status === "processing") return ["warn", "обробляється"];
  if (item.status === "failed") return ["error", "помилка"];
  return item.mistakes.length === 0 ? ["ok", "Без помилок"] : ["error", `Помилок: ${item.mistakes.length}`];
}

/** Аналізи, згруповані за днем (за місцевим часом), найновіші зверху. */
export function groupByDay(items: HistoryItem[]): { key: string; label: string; items: HistoryItem[] }[] {
  const groups: { key: string; label: string; items: HistoryItem[] }[] = [];
  for (const item of items) {
    const key = localDayKey(new Date(item.created_at));
    const last = groups[groups.length - 1];
    if (last?.key === key) last.items.push(item);
    else groups.push({ key, label: dayLabel(item.created_at), items: [item] });
  }
  return groups;
}

function HistoryRow({ item }: { item: HistoryItem }) {
  const [tone, text] = statusTag(item);
  const Icon = item.source === "live" ? Camera : Film;
  const parts = [clock(item.created_at), item.source === "live" ? "наживо" : "відео"];
  if (item.rep_count !== null) parts.push(`${item.rep_count} повт.`);
  return (
    <li>
      <Link className="history-row" to={target(item)}>
        <span className="history-lead" aria-hidden>
          <Icon />
        </span>
        <span className="history-copy">
          <strong>{EXERCISE_NAMES[item.exercise] ?? item.exercise}</strong>
          <span>{parts.join(" · ")}</span>
        </span>
        <Tag tone={tone}>{text}</Tag>
      </Link>
    </li>
  );
}

export default function HistoryPage() {
  const [user, setUser] = useState<CurrentUser | null>(() => getCurrentUser());
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Exercise | "all">("all");

  const load = useCallback(() => {
    if (!user) return;
    setError(null);
    setItems(null);
    listAnalyses(20)
      .then(setItems)
      .catch((e: Error) => {
        // Сесія протухла — показуємо вхід, а не помилку
        if (e instanceof ApiError && e.status === 401) {
          setCurrentUser(null);
          setUser(null);
        } else setError(e.message);
      });
  }, [user]);

  useEffect(load, [load]);
  // Вийшли чи увійшли в іншій вкладці — не показуємо тут історію старого акаунта
  useEffect(() => onCurrentUserChange(setUser), []);


  const groups = useMemo(
    () => groupByDay((items ?? []).filter((i) => filter === "all" || i.exercise === filter)),
    [items, filter],
  );

  // Після всіх хуків: кількість хуків між рендерами не має змінюватись
  if (!user) {
    return (
      <div className="stack history">
        <TopHeader sub="Твої тренування" title="Історія" />
        <p className="muted">Увійди, щоб бачити свою історію.</p>
        <UserCard onChange={setUser} />
      </div>
    );
  }

  return (
    <div className="stack history">
      <TopHeader sub="Твої аналізи, останні 20" title="Історія" />

      {error && (
        <>
          <Alert tone="error" title={error} role="alert">
            Перевір інтернет і спробуй ще раз.
          </Alert>
          <Button kind="secondary" icon={RefreshCw} block onClick={load}>
            Оновити
          </Button>
        </>
      )}

      {!items && !error && <p className="muted">Завантаження…</p>}

      {items?.length === 0 && (
        <div className="page-center history-empty">
          <IconCircle icon={History} />
          <h1>Ще немає жодного аналізу.</h1>
          <p className="muted">Зроби перший підхід наживо або завантаж відео — результат з'явиться тут.</p>
          <ButtonLink kind="primary" to="/">
            Почати
          </ButtonLink>
        </div>
      )}

      {items && items.length > 0 && (
        <>
          <div className="chips" role="group" aria-label="Вправа">
            <Chip pressed={filter === "all"} onClick={() => setFilter("all")}>
              Усі
            </Chip>
            {EXERCISES.map((e) => (
              <Chip key={e} pressed={filter === e} onClick={() => setFilter(e)}>
                {EXERCISE_NAMES[e]}
              </Chip>
            ))}
          </div>
          {groups.length === 0 && <p className="muted">Аналізів цієї вправи ще немає.</p>}
          {groups.map((g) => (
            <section key={g.key} className="stack-sm" aria-label={g.label}>
              <h2 className="history-day">{g.label}</h2>
              <ul className="history-list">
                {g.items.map((item) => (
                  <HistoryRow key={item.id} item={item} />
                ))}
              </ul>
            </section>
          ))}
        </>
      )}
    </div>
  );
}
