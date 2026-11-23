# pushups: перевірка на розмітці

Згенеровано `python -m tools.evaluate pushups` з `data/labels/pushups.csv`. Розмітка з `labeled_by=claude-draft` — чернетка, її варто підтвердити людині.

Оцінено відео: 62 (впевненість high/medium); ще 5 з low — лише для довідки.
Вердикт good/bad збігся з розміткою: **61/62**.

## По правилах

| правило | TP | FP | FN | TN | точність | повнота |
|---|---|---|---|---|---|---|
| Неповна амплітуда внизу | 0 | 1 | 0 | 61 | 0% | — (немає прикладів) |
| Руки не випрямляються вгорі | 3 | 0 | 0 | 59 | 100% | 100% |
| Провисання таза | 2 | 0 | 0 | 60 | 100% | 100% |
| Таз задертий угору | 1 | 0 | 0 | 61 | 100% | 100% |
| Голова не на лінії з корпусом | 4 | 1 | 0 | 57 | 80% | 100% |

TP — помилку знайдено правильно, FP — хибна тривога, FN — пропущена помилка, TN — правильно «немає».

## Розбіжності

| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |
|---|---|---|---|---|---|
| 01b09356-3985-474f-827f-20c79cfcda78 | hip_sag | FP (хибна тривога) | Голова не на лінії з корпусом | 141° | 75% |
| Copy of push up 1 | good | FP (хибна тривога) | Неповна амплітуда внизу | 106° | 100% |

## Відео з низькою впевненістю розмітки

| відео | розмітка | передбачено | правило | медіана метрики | частка повторень |
|---|---|---|---|---|---|
| v_PushUps_g17_c03 | good | FP (хибна тривога) | Голова не на лінії з корпусом | 148° | 50% |
| Copy of push up 116 | good | FP (хибна тривога) | Таз задертий угору | -15° | 100% |

## Усі відео (медіани метрик по повтореннях, градуси)

| відео | розмітка | впевн. | повторень | elbow_bottom | elbow_top | bend_sag | bend_pike | neck | передбачено |
|---|---|---|---|---|---|---|---|---|---|
| 01b09356-3985-474f-827f-20c79cfcda78 | hip_sag | medium | 4 | 60 | 158 | 27 | 11 | 141 | hip_sag; head_position |
| 10cad66c-a298-4de5-ac55-16ff825f8101 | head_position | medium | 14 | 68 | 145 | 9 | 2 | 141 | head_position |
| 57f76c55-838a-4184-9ad0-effced296b5c | head_position | medium | 13 | 70 | 150 | 10 | 3 | 143 | head_position |
| 5b596f14-2afd-45c1-a79b-f5b61bf050a7 | head_position | medium | 5 | 72 | 143 | 11 | 7 | 134 | head_position |
| 5e507b14-eaeb-4b1a-9ff0-3de5883d0d22 | no_lockout | medium | 18 | 64 | 125 | 13 | 9 | 149 | no_lockout |
| 64f7ef6d-5a82-48e1-b75f-cca64f151315 | hip_sag; head_position | medium | 12 | 76 | 163 | 15 | 4 | 142 | hip_sag; head_position |
| a31bfef9-b3ea-4fb9-8541-572fa62f15bb | no_lockout | medium | 18 | 62 | 126 | 14 | 9 | 154 | no_lockout |
| bd26f1c8-271f-45d2-a877-0deaa4f6e6f2 | no_lockout | medium | 17 | 64 | 131 | 10 | 6 | 149 | no_lockout |
| v_PushUps_g01_c02 | hip_pike | medium | 2 | 69 | 165 | -7 | -12 | 171 | hip_pike |
| 02dd7b9d-c7fe-41b8-993a-e250b07a5ceb | good | medium | 10 | 55 | 154 | -4 | -8 | 164 | — |
| 53f39e2a-4ca3-45d1-af84-6ddfde7ff818 | good | medium | 12 | 56 | 158 | 0 | -5 | 171 | — |
| 6e4f0e04-4dbd-476c-9884-a476bd7a2c33 | good | medium | 10 | 56 | 159 | -6 | -9 | 163 | — |
| Copy of push up 1 | good | medium | 1 | 106 | 169 | -4 | -8 | 170 | shallow_bottom |
| Copy of push up 100 | good | high | 1 | 70 | 173 | 6 | 0 | 163 | — |
| Copy of push up 101 | good | high | 1 | 69 | 171 | 7 | 2 | 161 | — |
| Copy of push up 102 | good | high | 1 | 65 | 168 | 7 | 4 | 163 | — |
| Copy of push up 113 | good | high | 1 | 64 | 171 | 6 | 3 | 161 | — |
| Copy of push up 114 | good | high | 1 | 69 | 171 | 7 | 3 | 163 | — |
| Copy of push up 115 | good | high | 1 | 60 | 178 | -1 | -6 | 166 | — |
| Copy of push up 116 | good | low | 1 | 64 | 171 | 0 | -15 | 166 | hip_pike |
| Copy of push up 127 | good | high | 1 | 65 | 173 | 8 | -0 | 166 | — |
| Copy of push up 129 | good | high | 1 | 68 | 172 | 7 | 1 | 169 | — |
| Copy of push up 131 | good | high | 1 | 61 | 148 | 6 | 1 | 153 | — |
| Copy of push up 132 | good | high | 1 | 60 | 147 | 5 | -2 | 152 | — |
| Copy of push up 133 | good | high | 1 | 61 | 149 | 6 | 1 | 154 | — |
| Copy of push up 134 | good | high | 1 | 61 | 148 | 7 | 1 | 155 | — |
| Copy of push up 135 | good | high | 1 | 59 | 147 | 6 | 0 | 154 | — |
| Copy of push up 136 | good | high | 1 | 63 | 146 | 5 | -1 | 160 | — |
| Copy of push up 137 | good | high | 1 | 60 | 142 | 5 | -1 | 163 | — |
| Copy of push up 138 | good | high | 1 | 60 | 144 | 5 | -1 | 162 | — |
| Copy of push up 140 | good | high | 1 | 61 | 151 | 7 | -2 | 158 | — |
| Copy of push up 141 | good | high | 1 | 60 | 153 | 6 | 0 | 164 | — |
| Copy of push up 142 | good | high | 1 | 56 | 155 | 5 | 2 | 174 | — |
| Copy of push up 144 | good | high | 1 | 61 | 153 | 7 | 4 | 164 | — |
| Copy of push up 146 | good | high | 1 | 64 | 168 | 0 | -4 | 162 | — |
| Copy of push up 147 | good | high | 1 | 66 | 168 | 1 | -2 | 164 | — |
| Copy of push up 148 | good | high | 1 | 68 | 168 | 1 | -1 | 161 | — |
| Copy of push up 162 | good | high | 1 | 52 | 159 | 5 | 3 | 153 | — |
| Copy of push up 163 | good | high | 1 | 55 | 161 | 6 | 3 | 153 | — |
| Copy of push up 164 | good | high | 1 | 51 | 162 | 4 | 2 | 157 | — |
| Copy of push up 165 | good | high | 1 | 51 | 162 | 5 | 1 | 157 | — |
| Copy of push up 173 | good | medium | 1 | 74 | 170 | 7 | 2 | 150 | — |
| Copy of push up 174 | good | medium | 1 | 79 | 169 | 8 | 1 | 159 | — |
| Copy of push up 175 | good | medium | 1 | 82 | 161 | 9 | 2 | 154 | — |
| Copy of push up 177 | good | high | 1 | 69 | 171 | 9 | 4 | 155 | — |
| Copy of push up 178 | good | high | 1 | 72 | 172 | 8 | 1 | 153 | — |
| Copy of push up 186 | good | high | 1 | 62 | 175 | 2 | -2 | 163 | — |
| Copy of push up 187 | good | high | 1 | 68 | 172 | 2 | -5 | 165 | — |
| Copy of push up 188 | good | high | 1 | 65 | 170 | 5 | -1 | 164 | — |
| Copy of push up 197 | good | low | 1 | 75 | 164 | 9 | -4 | 153 | — |
| Copy of push up 2 | good | medium | 1 | 83 | 171 | 2 | -3 | 173 | — |
| Copy of push up 3 | good | medium | 1 | 87 | 169 | 3 | -3 | 172 | — |
| Copy of push up 4 | good | medium | 1 | 82 | 170 | 4 | -1 | 170 | — |
| Copy of push up 47 | good | low | 1 | 59 | 170 | 13 | 10 | 163 | — |
| Copy of push up 5 | good | medium | 1 | 91 | 171 | 4 | 1 | 169 | — |
| Copy of push up 6 | good | medium | 1 | 85 | 170 | 4 | 2 | 169 | — |
| Copy of push up 7 | good | medium | 1 | 89 | 170 | 5 | 2 | 169 | — |
| Copy of push up 78 | good | medium | 1 | 96 | 179 | 6 | 4 | 165 | — |
| Copy of push up 79 | good | medium | 1 | 83 | 179 | 7 | 2 | 166 | — |
| Copy of push up 80 | good | high | 1 | 60 | 175 | 8 | 5 | 153 | — |
| Copy of push up 83 | good | high | 1 | 57 | 168 | 4 | -2 | 171 | — |
| Copy of push up 85 | good | high | 1 | 61 | 171 | 5 | -2 | 172 | — |
| v_PushUps_g17_c02 | good | low | 2 | 82 | 175 | -1 | -3 | 158 | — |
| v_PushUps_g17_c03 | good | low | 2 | 87 | 171 | -1 | -4 | 148 | head_position |
| v_PushUps_g19_c03 | good | high | 3 | 76 | 173 | 0 | -4 | 160 | — |
| v_PushUps_g25_c01 | good | high | 1 | 75 | 167 | 1 | -5 | 172 | — |
| v_PushUps_g25_c02 | good | high | 2 | 55 | 166 | 6 | 1 | 167 | — |
