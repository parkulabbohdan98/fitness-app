"""Порівняння сесії з попередньою (крок 4): які помилки зникли, лишились, з'явились. Без LLM.

Порівнюємо помилки відео (result.mistakes — щонайменше в половині повторень) і амплітуду (max_excess):
це те, що людина бачить на екрані огляду, тож прогрес збігається з тим, що їй показували.
"""

# Зміну амплітуди менше за стільки градусів вважаємо шумом трекінгу, а не прогресом
NOISE_DEGREES = 2.0
IMPROVED, WORSE, SAME = "improved", "worse", "same"


def compare_sessions(previous, current):
    """Два результати аналізу (docs/team/contract.md §2) → {fixed, remaining, new, rep_count}.

    remaining — [{code, name, before, after, trend}], before/after — max_excess у градусах (або %).
    """
    before = {m["code"]: m for m in previous.get("mistakes", [])}
    after = {m["code"]: m for m in current.get("mistakes", [])}
    remaining = []
    for code in after:
        if code not in before:
            continue
        old, new = before[code]["max_excess"], after[code]["max_excess"]
        remaining.append({"code": code, "name": after[code]["name"], "before": old, "after": new,
                          "trend": _trend(old, new)})
    return {
        "fixed": [{"code": code, "name": m["name"]} for code, m in before.items() if code not in after],
        "remaining": remaining,
        "new": [{"code": code, "name": m["name"]} for code, m in after.items() if code not in before],
        "rep_count": {"before": previous.get("rep_count"), "after": current.get("rep_count")},
    }


def _trend(before, after):
    if after <= before - NOISE_DEGREES:
        return IMPROVED
    if after >= before + NOISE_DEGREES:
        return WORSE
    return SAME
