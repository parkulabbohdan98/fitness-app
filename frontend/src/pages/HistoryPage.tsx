import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { EXERCISE_NAMES, listAnalyses, type HistoryItem } from "../api";

const STATUS_TEXT: Record<HistoryItem["status"], string> = {
  processing: "обробляється",
  done: "готово",
  failed: "помилка",
};

const dateFormat = new Intl.DateTimeFormat("uk-UA", { dateStyle: "medium", timeStyle: "short" });

function target(item: HistoryItem) {
  return item.status === "processing" ? `/analyses/${item.id}` : `/review/${item.id}`;
}

export default function HistoryPage() {
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listAnalyses(20)
      .then(setItems)
      .catch((e: Error) => setError(e.message));
  }, []);

  return (
    <section className="stack">
      <h1>Історія</h1>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!items && !error && <p className="muted">Завантаження…</p>}
      {items?.length === 0 && (
        <div className="card stack">
          <p>Ще немає жодного аналізу.</p>
          <Link className="button" to="/">
            Почати
          </Link>
        </div>
      )}
      {items && items.length > 0 && (
        <ul className="list">
          {items.map((item) => (
            <li key={item.id}>
              <Link className="card history-item" to={target(item)}>
                <div className="history-row">
                  <strong>{EXERCISE_NAMES[item.exercise] ?? item.exercise}</strong>
                  <span className={`history-status ${item.status}`}>{STATUS_TEXT[item.status]}</span>
                </div>
                <div className="muted history-row">
                  <span>
                    {dateFormat.format(new Date(item.created_at))} · {item.source === "live" ? "наживо" : "відео"}
                  </span>
                  {item.rep_count !== null && <span>{item.rep_count} повт.</span>}
                </div>
                {item.status === "done" && (
                  <div className="muted">
                    {item.mistakes.length === 0 ? "Без помилок" : `Помилок: ${item.mistakes.length}`}
                  </div>
                )}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
