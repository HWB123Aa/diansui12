from datetime import date, timedelta

MIN_EASE = 1.3
MAX_EASE = 3.0
MAX_INTERVAL = 365

def _clamp(value, low, high):
    return max(low, min(high, value))

def next_state(state, quality):
    quality = int(quality)
    ease = float(state.get("ease") or 2.5)
    interval = int(state.get("interval_days") or 0)
    streak = int(state.get("streak") or 0)
    lapses = int(state.get("lapses") or 0)
    reviews = int(state.get("reviews") or 0)

    if quality == 0:

        interval = 0
        ease -= 0.20
        streak = 0
        lapses += 1
    elif quality == 1:

        interval = 1
        ease -= 0.15
        streak = 0
        lapses += 1
    elif quality == 2:
        streak += 1
        if interval <= 0:
            interval = 1
        elif interval == 1:
            interval = 3
        else:
            interval = int(round(interval * ease))
    else:
        streak += 1
        ease += 0.10
        if interval <= 0:
            interval = 3
        elif interval == 1:
            interval = 5
        else:
            interval = int(round(interval * ease * 1.15))

    ease = _clamp(ease, MIN_EASE, MAX_EASE)
    interval = _clamp(interval, 0, MAX_INTERVAL)
    next_day = date.today() + timedelta(days=interval)

    return {
        "next_date": next_day.isoformat(),
        "interval_days": interval,
        "ease": round(ease, 2),
        "streak": streak,
        "lapses": lapses,
        "reviews": reviews + 1,
        "last_quality": quality,
    }

def mastery_level(state):
    if not state:
        return 0
    quality = state.get("last_quality")
    if quality is not None:
        return int(quality)

    interval = int(state.get("interval_days") or 0)
    streak = int(state.get("streak") or 0)
    if interval >= 21 and streak >= 3:
        return 3
    if interval >= 7:
        return 2
    if interval >= 1:
        return 1
    return 0
