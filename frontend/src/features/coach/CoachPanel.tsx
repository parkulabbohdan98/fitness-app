// Тренер під екраном огляду (TASK кроки 3–4): LLM-рев'ю з вердиктами судді → запитання до людини →
// план наступного тренування → «Записати наступне тренування» (наступне відео прив'язується до плану).

import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import type { AnalysisResult, Exercise } from "../../api";
import {
  getAnswers,
  getCritique,
  getLatestPlan,
  getProgress,
  saveAnswers,
  startCritique,
  startPlan,
  type Critique,
  type Plan,
  type ProgressInfo,
  type Verdict,
} from "../../api/coach";
import { Alert, Button, Spinner, Tag } from "../../components/ui";
import { getCurrentUser, setPendingPlan } from "../../user";
import "./coach.css";

export const COACH_POLL_MS = 2500;

const VERDICT_TAGS: Record<Verdict, { tone: "error" | "ok" | "warn"; text: string }> = {
  confirmed: { tone: "error", text: "є" },
  rejected: { tone: "ok", text: "хибна тривога" },
  uncertain: { tone: "warn", text: "не певно" },
};
const TRENDS = { improved: "краще", worse: "гірше", same: "без змін" } as const;

const isNotFound = (e: unknown) => (e as { status?: number }).status === 404;

/** Опитує load(), поки результат у статусі processing; повертає останній результат або помилку. */
function usePolled<T extends { status: string }>(load: (() => Promise<T>) | null) {
  const [value, setValue] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!load) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async () => {
      try {
        const next = await load();
        if (cancelled) return;
        setValue(next);
        setError(null);
        if (next.status === "processing") timer = setTimeout(tick, COACH_POLL_MS);
      } catch (e) {
        if (!cancelled) setError((e as Error).message);
      }
    };
    void tick();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [load]);
  return { value, error };
}

export interface CoachPanelProps {
  analysisId: string;
  exercise: Exercise;
  result: AnalysisResult;
}

export default function CoachPanel({ analysisId, exercise, result }: CoachPanelProps) {
  // Рев'ю: якщо його ще не запускали (404) — запускаємо, далі опитуємо
  const [critiqueLoader] = useState(() => async (): Promise<Critique> => {
    try {
      return await getCritique(analysisId);
    } catch (e) {
      if (!isNotFound(e)) throw e;
      await startCritique(analysisId);
      return getCritique(analysisId);
    }
  });
  const { value: critique, error: critiqueError } = usePolled(critiqueLoader);
  const [planLoader, setPlanLoader] = useState<(() => Promise<Plan>) | null>(null);
  const { value: plan, error: planError } = usePolled(planLoader);
  const [progress, setProgress] = useState<ProgressInfo | null>(null);

  useEffect(() => {
    getProgress(analysisId).then((p) => setProgress(p.progress)).catch(() => setProgress(null));
    // Якщо план уже складали — показуємо його одразу
    getLatestPlan(analysisId)
      .then(() => setPlanLoader(() => () => getLatestPlan(analysisId)))
      .catch(() => undefined);
  }, [analysisId]);

  const names = Object.fromEntries(result.rules.map((r) => [r.code, r.name]));

  if (critiqueError) return <Alert tone="warn" title="Рев'ю тренера недоступне">{critiqueError}</Alert>;
  if (!critique || critique.status === "processing") {
    return (
      <section className="card coach-loading" aria-live="polite">
        <Spinner size={28} />
        <p className="muted">Тренер переглядає кадри й готує рев'ю…</p>
      </section>
    );
  }
  if (critique.status === "failed" || !critique.review) {
    return <Alert tone="error" title="Не вдалося підготувати рев'ю">{critique.error}</Alert>;
  }
  const review = critique.review;

  return (
    <div className="stack coach">
      <section className="card stack-sm" aria-labelledby="coach-review">
        <div className="coach-head">
          <h2 id="coach-review" className="section-title">Рев'ю тренера</h2>
          <Tag tone="accent">{review.source === "llm" ? "ШІ-тренер" : "без ШІ"}</Tag>
        </div>
        <p>{review.summary}</p>
        {progress && <ProgressBlock progress={progress} />}
        {review.mistakes.length > 0 && (
          <ul className="coach-list">
            {review.mistakes.map((m) => (
              <li key={m.code}>
                <strong>{m.name}.</strong> {m.text}
              </li>
            ))}
          </ul>
        )}
        <h3 className="small">Поради</h3>
        <ul className="coach-list">
          {review.advice.map((tip) => (
            <li key={tip}>{tip}</li>
          ))}
        </ul>
        {critique.verdicts.length > 0 && (
          <details className="coach-verdicts">
            <summary>Як ШІ перевірив помилки алгоритму ({critique.verdicts.length})</summary>
            <ul>
              {critique.verdicts.map((v) => (
                <li key={v.error_id}>
                  <span>
                    №{v.rep_index} · {names[v.code] ?? v.code}
                  </span>
                  <Tag tone={VERDICT_TAGS[v.verdict].tone}>{VERDICT_TAGS[v.verdict].text}</Tag>
                  <span className="muted small">{v.reason}</span>
                </li>
              ))}
            </ul>
          </details>
        )}
      </section>

      {plan?.status === "done" && plan.plan ? (
        <PlanCard plan={plan} exercise={exercise} />
      ) : (
        <QuestionsCard
          analysisId={analysisId}
          questions={review.questions}
          busy={plan?.status === "processing"}
          error={planError ?? (plan?.status === "failed" ? plan.error : null)}
          onPlan={() => setPlanLoader(() => () => getLatestPlan(analysisId))}
        />
      )}
    </div>
  );
}

function ProgressBlock({ progress }: { progress: ProgressInfo }) {
  return (
    <div className="coach-progress" aria-label="Порівняно з минулим разом">
      <span className="eyebrow">Порівняно з минулим разом</span>
      <div className="chips">
        {progress.fixed.map((m) => (
          <Tag key={m.code} tone="ok">✓ {m.name}</Tag>
        ))}
        {progress.remaining.map((m) => (
          <Tag key={m.code} tone={m.trend === "improved" ? "ok" : m.trend === "worse" ? "error" : "warn"}>
            {m.name}: {Math.round(m.before)}° → {Math.round(m.after)}° ({TRENDS[m.trend]})
          </Tag>
        ))}
        {progress.new.map((m) => (
          <Tag key={m.code} tone="error">нове: {m.name}</Tag>
        ))}
      </div>
    </div>
  );
}

interface QuestionsProps {
  analysisId: string;
  questions: string[];
  busy: boolean;
  error: string | null;
  onPlan: () => void;
}

function QuestionsCard({ analysisId, questions, busy, error, onPlan }: QuestionsProps) {
  const [answers, setAnswers] = useState<string[]>(() => questions.map(() => ""));
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);

  useEffect(() => {
    getAnswers(analysisId)
      .then((saved) => setAnswers(questions.map((q) => saved.find((a) => a.question === q)?.answer ?? "")))
      .catch(() => undefined);
  }, [analysisId, questions]);

  async function submit() {
    setSending(true);
    setSendError(null);
    try {
      const filled = questions
        .map((question, i) => ({ question, answer: answers[i].trim() }))
        .filter((a) => a.answer);
      if (filled.length) await saveAnswers(analysisId, filled);
      await startPlan(analysisId);
      onPlan();
    } catch (e) {
      setSendError((e as Error).message);
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="card stack-sm" aria-labelledby="coach-questions">
      <h2 id="coach-questions" className="section-title">Кілька запитань</h2>
      <p className="muted small">Відповіді допоможуть скласти план саме під тебе. Можна пропустити.</p>
      {questions.map((question, i) => (
        <label key={question} className="coach-question">
          <span>{question}</span>
          <textarea
            rows={2}
            value={answers[i]}
            maxLength={1000}
            onChange={(e) => setAnswers((prev) => prev.map((a, j) => (j === i ? e.target.value : a)))}
          />
        </label>
      ))}
      {(sendError || error) && (
        <Alert tone="error" title="Не вдалося скласти план" role="alert">
          {sendError || error}
        </Alert>
      )}
      <Button kind="primary" block onClick={submit} disabled={sending || busy}>
        {busy || sending ? "Складаю план…" : "Скласти план наступного тренування"}
      </Button>
    </section>
  );
}

function PlanCard({ plan, exercise }: { plan: Plan; exercise: Exercise }) {
  const navigate = useNavigate();
  const content = plan.plan!;
  const user = getCurrentUser();

  function recordNext() {
    setPendingPlan({ planId: plan.id, exercise });
    navigate(`/exercise/${exercise}`);
  }

  return (
    <section className="card stack-sm" aria-labelledby="coach-plan">
      <div className="coach-head">
        <h2 id="coach-plan" className="section-title">План наступного тренування</h2>
        <Tag tone="accent">{content.source === "llm" ? "ШІ-тренер" : "без ШІ"}</Tag>
      </div>
      <p>{content.summary}</p>
      <h3 className="small">На чому зосередитись</h3>
      <ol className="coach-list">
        {content.focus.map((f) => (
          <li key={f.title}>
            <strong>{f.title}</strong> — <span className="coach-cue">«{f.cue}»</span>
          </li>
        ))}
      </ol>
      {content.drills.length > 0 && (
        <>
          <h3 className="small">Допоміжні вправи</h3>
          <ul className="coach-list">
            {content.drills.map((d) => (
              <li key={d.name}>
                <strong>{d.name}</strong> · {d.dosage} — <span className="muted">{d.why}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <h3 className="small">Навантаження</h3>
      <p>
        <strong>
          {content.load.sets} × {content.load.reps}
        </strong>{" "}
        · {content.load.weight}
        <br />
        <span className="muted small">{content.load.note}</span>
      </p>
      <h3 className="small">Як зняти наступне відео</h3>
      <ul className="coach-list">
        {content.filming.map((tip) => (
          <li key={tip}>{tip}</li>
        ))}
      </ul>
      {!user && (
        <Alert tone="warn" title="Ти не вказав ім'я">
          Вкажи його на головній — тоді наступне відео порівняємо з цим і план збережеться в історії.
        </Alert>
      )}
      <Button kind="primary" block onClick={recordNext}>
        Записати наступне тренування
      </Button>
    </section>
  );
}
