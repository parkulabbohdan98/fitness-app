import { Link } from "react-router-dom";

export default function HomePage() {
  return (
    <section className="stack">
      <h1>Перевір техніку вправи</h1>
      <p className="muted">Сторінки завантаження й живого режиму — у наступних кроках.</p>
      <Link className="button" to="/review/example">
        Приклад огляду
      </Link>
    </section>
  );
}
