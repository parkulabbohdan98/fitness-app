import { ButtonLink } from "../components/ui";

export default function NotFoundPage() {
  return (
    <div className="not-found">
      <div className="page-center">
        <span className="not-found-code" aria-hidden>
          404
        </span>
        <h1>Сторінку не знайдено</h1>
        <p className="muted">Посилання застаріло або аналіз уже видалено.</p>
      </div>
      <div className="page-bottom">
        <ButtonLink kind="primary" size="lg" block to="/">
          На головну
        </ButtonLink>
      </div>
    </div>
  );
}
