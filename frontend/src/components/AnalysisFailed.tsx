import { TriangleAlert } from "lucide-react";

import type { Exercise } from "../api";
import { Alert, ButtonLink, IconCircle } from "./ui";
import { ScreenHeader } from "./ui/layout";

/** Аналіз не вдався (сторінки статусу й огляду): причина і що робити далі. */
export default function AnalysisFailed({ message, exercise }: { message: string | null; exercise?: Exercise }) {
  return (
    <div className="analysis-failed">
      <ScreenHeader back="/history" />
      <div className="page-center">
        <IconCircle icon={TriangleAlert} tone="error" />
        <h1>Не вдалося проаналізувати відео</h1>
        <div className="full-width">
          <Alert tone="error" title={message ?? "Невідома помилка"} role="alert" />
        </div>
      </div>
      <div className="page-bottom">
        <ButtonLink kind="primary" size="lg" block to={exercise ? `/upload?exercise=${exercise}` : "/"}>
          Спробувати ще раз
        </ButtonLink>
        <ButtonLink kind="ghost" block to="/">
          На головну
        </ButtonLink>
      </div>
    </div>
  );
}
