# squats: перевірка на розмітці

Згенеровано `python -m tools.evaluate squats` з `data/labels/squats.csv`. Розмітка з `labeled_by=claude-draft` — чернетка, її варто підтвердити людині.

## Кількість повторень

Правильно пораховано: **2/2 (100%)**, мета ≥ 90% — виконано.
Відео без rep_count у розмітці: 42.

Оцінено відео: 25 (впевненість high/medium); ще 19 з low — лише для довідки.
Вердикт good/bad збігся з розміткою: **19/25**.

## По правилах

| правило | TP | FP | FN | TN | точність | повнота |
|---|---|---|---|---|---|---|
| Недостатня глибина | 9 | 1 | 0 | 15 | 90% | 100% |
| Надмірний нахил корпусу вперед | 1 | 7 | 3 | 14 | 12% | 25% |
| Голова не на лінії зі спиною | 0 | 3 | 1 | 21 | 0% | 0% |
| Відрив п'ят від підлоги | 0 | 5 | 0 | 20 | 0% | — (немає прикладів) |
| Нерівний темп повторень | 0 | 0 | 0 | 25 | — | — (немає прикладів) |

TP — помилку знайдено правильно, FP — хибна тривога, FN — пропущена помилка, TN — правильно «немає».

## Розбіжності

| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |
|---|---|---|---|---|---|
| subject_001_squat_good_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 26° | 50% |
| subject_001_squat_good_side1 | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 142° | 95% |
| subject_001_squat_good_side1 | good | FP (хибна тривога) | Голова не на лінії зі спиною | 75° | 86% |
| subject_001_squat_good_side1 | good | FP (хибна тривога) | Відрив п'ят від підлоги | 27° | 67% |
| subject_007_squat_bad_side | forward_lean | FP (хибна тривога) | Відрив п'ят від підлоги | 30° | 71% |
| subject_008_squat_bad_side | shallow_depth | FP (хибна тривога) | Надмірний нахил корпусу вперед | 30° | 100% |
| subject_009_squat_bad_side | shallow_depth | FP (хибна тривога) | Надмірний нахил корпусу вперед | 23° | 75% |
| subject_009_squat_good_side | shallow_depth | FP (хибна тривога) | Надмірний нахил корпусу вперед | 36° | 100% |
| subject_010_squat_bad_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 32° | 93% |
| subject_010_squat_good_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 21° | 62% |
| subject_012_squat_bad_side | shallow_depth | FP (хибна тривога) | Голова не на лінії зі спиною | 113° | 86% |
| subject_012_squat_good_side | shallow_depth | FP (хибна тривога) | Голова не на лінії зі спиною | 110° | 92% |
| subject_013_squat_bad_side | good | FP (хибна тривога) | Недостатня глибина | 16° | 64% |
| subject_018_squat_bad_side | forward_lean | FN (пропуск) | Надмірний нахил корпусу вперед | 7° | 0% |
| subject_018_squat_bad_side | forward_lean | FP (хибна тривога) | Відрив п'ят від підлоги | 25° | 100% |
| subject_021_squat_bad_side | shallow_depth | FP (хибна тривога) | Відрив п'ят від підлоги | 25° | 87% |
| subject_024_squat_bad_side | forward_lean; head_position | FN (пропуск) | Надмірний нахил корпусу вперед | 6° | 9% |
| subject_024_squat_bad_side | forward_lean; head_position | FN (пропуск) | Голова не на лінії зі спиною | 146° | 0% |
| subject_024_squat_bad_side | forward_lean; head_position | FP (хибна тривога) | Відрив п'ят від підлоги | 32° | 100% |
| subject_024_squat_good_side | forward_lean | FN (пропуск) | Надмірний нахил корпусу вперед | 11° | 11% |

## Відео з низькою впевненістю розмітки

| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |
|---|---|---|---|---|---|
| subject_002_squat_bad_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 86° | 50% |
| subject_002_squat_bad_side | good | FP (хибна тривога) | Голова не на лінії зі спиною | 124° | 100% |
| subject_002_squat_bad_side | good | FP (хибна тривога) | Відрив п'ят від підлоги | 45° | 100% |
| subject_003_squat_good_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 21° | 58% |
| subject_003_squat_good_side | good | FP (хибна тривога) | Голова не на лінії зі спиною | 130° | 53% |
| subject_004_squat_bad_side | good | FP (хибна тривога) | Недостатня глибина | 33° | 100% |
| subject_005_squat_good_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 33° | 100% |
| subject_008_squat_good_side | shallow_depth | FP (хибна тривога) | Надмірний нахил корпусу вперед | 35° | 100% |
| subject_011_squat_bad_side | good | FP (хибна тривога) | Недостатня глибина | 17° | 54% |
| subject_014_squat_good_side | shallow_depth | FN (пропуск) | Недостатня глибина | 7° | 6% |
| subject_017_squat_bad_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 39° | 58% |
| subject_017_squat_bad_side | good | FP (хибна тривога) | Відрив п'ят від підлоги | 41° | 67% |
| subject_017_squat_good_side | good | FP (хибна тривога) | Недостатня глибина | 18° | 67% |
| subject_017_squat_good_side | good | FP (хибна тривога) | Відрив п'ят від підлоги | 24° | 83% |
| subject_019_squat_bad_side | shallow_depth | FP (хибна тривога) | Відрив п'ят від підлоги | 24° | 86% |
| subject_020_squat_good_side | good | FP (хибна тривога) | Недостатня глибина | 19° | 100% |
| subject_022_squat_bad_side | good | FP (хибна тривога) | Недостатня глибина | 27° | 100% |
| subject_022_squat_bad_side | good | FP (хибна тривога) | Відрив п'ят від підлоги | 35° | 100% |
| subject_026_squat_good_side | good | FP (хибна тривога) | Недостатня глибина | 6° | 50% |
| subject_026_squat_good_side | good | FP (хибна тривога) | Надмірний нахил корпусу вперед | 59° | 83% |
| subject_026_squat_good_side | good | FP (хибна тривога) | Відрив п'ят від підлоги | 54° | 75% |

## Усі відео (медіани метрик по повтореннях, градуси)

| відео | розмітка | впевн. | повторень | thigh_bottom | lean_excess | neck | heel_lift | tempo_dev | передбачено |
|---|---|---|---|---|---|---|---|---|---|
| subject_002_squat_good_side | forward_lean | low | 8 | -2 | 40 | 134 | 8 | 9 | forward_lean |
| subject_003_squat_bad_side | forward_lean | low | 19 | 10 | 26 | 140 | 4 | 5 | forward_lean |
| subject_004_squat_good_side | shallow_depth | medium | 10 | 21 | 14 | 148 | 9 | 4 | shallow_depth |
| subject_005_squat_bad_side | forward_lean | low | 17 | 3 | 24 | 150 | 10 | 0 | forward_lean |
| subject_007_squat_bad_side | forward_lean | medium | 14 | 3 | 20 | 142 | 30 | 9 | forward_lean; heel_lift |
| subject_007_squat_good_side | forward_lean | low | 13 | -2 | 50 | 140 | 9 | 12 | forward_lean |
| subject_008_squat_bad_side | shallow_depth | medium | 20 | 35 | 30 | 138 | 8 | 5 | shallow_depth; forward_lean |
| subject_008_squat_good_side | shallow_depth | low | 14 | 20 | 35 | 144 | 8 | 3 | shallow_depth; forward_lean |
| subject_009_squat_bad_side | shallow_depth | high | 16 | 48 | 23 | 131 | 5 | 7 | shallow_depth; forward_lean |
| subject_009_squat_good_side | shallow_depth | medium | 9 | 16 | 36 | 140 | 4 | 15 | shallow_depth; forward_lean |
| subject_012_squat_bad_side | shallow_depth | high | 14 | 48 | 6 | 113 | 7 | 7 | shallow_depth; head_position |
| subject_012_squat_good_side | shallow_depth | medium | 12 | 18 | 8 | 110 | 10 | 3 | shallow_depth; head_position |
| subject_014_squat_bad_side | shallow_depth | medium | 14 | 22 | 12 | 141 | 1 | 5 | shallow_depth |
| subject_014_squat_good_side | shallow_depth | low | 16 | 7 | 16 | 141 | 10 | 3 | — |
| subject_016_squat_bad_side | shallow_depth | medium | 12 | 33 | 8 | 145 | 6 | 9 | shallow_depth |
| subject_018_squat_bad_side | forward_lean | medium | 11 | 9 | 7 | 159 | 25 | 8 | heel_lift |
| subject_019_squat_bad_side | shallow_depth | low | 7 | 19 | 13 | 148 | 24 | 7 | shallow_depth; heel_lift |
| subject_021_squat_bad_side | shallow_depth | high | 15 | 36 | 0 | 145 | 25 | 7 | shallow_depth; heel_lift |
| subject_024_squat_bad_side | forward_lean; head_position | high | 11 | 3 | 6 | 146 | 32 | 8 | heel_lift |
| subject_024_squat_good_side | forward_lean | medium | 9 | 9 | 11 | 160 | 18 | 8 | — |
| subject_001_squat_good_side | good | medium | 2 | 3 | 26 | 157 | 12 | — | forward_lean |
| subject_001_squat_good_side1 | good | medium | 21 | -29 | 142 | 75 | 27 | 35 | forward_lean; head_position; heel_lift |
| subject_002_squat_bad_side | good | low | 2 | -14 | 86 | 124 | 45 | — | forward_lean; head_position; heel_lift |
| subject_003_squat_good_side | good | low | 19 | 1 | 21 | 130 | 13 | 4 | forward_lean; head_position |
| subject_004_squat_bad_side | good | low | 12 | 33 | 8 | 146 | 7 | 5 | shallow_depth |
| subject_005_squat_good_side | good | low | 17 | 12 | 33 | 157 | 6 | 4 | forward_lean |
| subject_010_squat_bad_side | good | medium | 15 | -5 | 32 | 147 | 13 | 3 | forward_lean |
| subject_010_squat_good_side | good | medium | 16 | -8 | 21 | 154 | 1 | 4 | forward_lean |
| subject_011_squat_bad_side | good | low | 13 | 17 | 3 | 155 | 7 | 13 | shallow_depth |
| subject_011_squat_good_side | good | low | 14 | 7 | -0 | 155 | 6 | 7 | — |
| subject_013_squat_bad_side | good | medium | 14 | 16 | 3 | 157 | 11 | 13 | shallow_depth |
| subject_013_squat_good_side | good | medium | 13 | -2 | 3 | 160 | 7 | 6 | — |
| subject_015_squat_bad_side | good | medium | 7 | -1 | 4 | 149 | 16 | 11 | — |
| subject_016_squat_good_side | good | high | 11 | 4 | 19 | 145 | 5 | 5 | — |
| subject_017_squat_bad_side | good | low | 12 | -3 | 39 | 137 | 41 | 3 | forward_lean; heel_lift |
| subject_017_squat_good_side | good | low | 12 | 18 | 11 | 140 | 24 | 4 | shallow_depth; heel_lift |
| subject_018_squat_good_side | good | high | 14 | 11 | 9 | 165 | 5 | 3 | — |
| subject_019_squat_good_side | good | medium | 10 | 14 | 18 | 145 | 7 | 2 | — |
| subject_020_squat_bad_side | good | medium | 11 | 8 | 1 | 150 | 8 | 6 | — |
| subject_020_squat_good_side | good | low | 15 | 19 | 4 | 148 | 6 | 3 | shallow_depth |
| subject_021_squat_good_side | good | low | 0 | — | — | — | — | — | — |
| subject_022_squat_bad_side | good | low | 16 | 27 | 3 | 140 | 35 | 2 | shallow_depth; heel_lift |
| subject_022_squat_good_side | good | medium | 14 | 15 | 4 | 147 | 7 | 3 | — |
| subject_026_squat_good_side | good | low | 12 | 6 | 59 | 146 | 54 | 6 | shallow_depth; forward_lean; heel_lift |
