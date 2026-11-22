import { Link } from "react-router-dom";

export default function NotFoundPage() {
  return (
    <section className="stack">
      <h1>Сторінку не знайдено</h1>
      <Link className="button" to="/">
        На головну
      </Link>
    </section>
  );
}
