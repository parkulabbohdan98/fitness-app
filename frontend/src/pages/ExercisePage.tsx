// Вибір способу: живий підхід або завантаження відео — після вибору вправи на головній.

import { ArrowRight, Camera, Upload, type LucideIcon } from "lucide-react";
import { Link, useParams } from "react-router-dom";

import { ALLOWED_EXTENSIONS, EXERCISE_NAMES, MAX_UPLOAD_MB } from "../api";
import { ScreenHeader } from "../components/ui/layout";
import { isExercise } from "../lib/exercise";
import NotFoundPage from "./NotFoundPage";

interface OptionProps {
  to: string;
  icon: LucideIcon;
  title: string;
  text: string;
  meta: string;
  accent?: boolean;
}

function Option({ to, icon: Icon, title, text, meta, accent }: OptionProps) {
  return (
    <Link to={to} className={accent ? "mode-card accent" : "mode-card"}>
      <div className="mode-card-top">
        <span className="mode-card-icon" aria-hidden>
          <Icon />
        </span>
        {accent && <span className="mode-card-badge">Рекомендовано</span>}
      </div>
      <div className="mode-card-copy">
        <h2>{title}</h2>
        <p>{text}</p>
      </div>
      <div className="mode-card-bottom">
        <span className="mono">{meta}</span>
        <span className="mode-card-arrow" aria-hidden>
          <ArrowRight />
        </span>
      </div>
    </Link>
  );
}

export default function ExercisePage() {
  const { exercise } = useParams();
  if (!isExercise(exercise)) return <NotFoundPage />;

  const formats = ALLOWED_EXTENSIONS.map((e) => e.slice(1).toUpperCase()).join(" · ");

  return (
    <div className="stack">
      <ScreenHeader
        back="/"
        eyebrow="Вправа"
        title={EXERCISE_NAMES[exercise]}
        lead="Порахуємо повторення й покажемо помилки. Обери, як знімати."
      />
      <Option
        accent
        to={`/live?exercise=${exercise}`}
        icon={Camera}
        title="Живий підхід"
        text="Камера телефона рахує повторення й підказує голосом просто під час підходу."
        meta="Камера · голосові підказки"
      />
      <Option
        to={`/upload?exercise=${exercise}`}
        icon={Upload}
        title="Завантажити відео"
        text="Готовий запис: розбір кожного повторення, помилки на відео й графіки кутів."
        meta={`${formats} · до ${MAX_UPLOAD_MB} МБ`}
      />
    </div>
  );
}
