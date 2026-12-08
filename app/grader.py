import re

_PUNCT = re.compile(r"[\s\u3000，。；、,.;:：!！?？\"'“”‘’()（）\-—_/\\]+")

def normalize(text):
    return _PUNCT.sub("", (text or "").strip().lower())

def _letters(text):
    return "".join(ch for ch in (text or "").upper() if "A" <= ch <= "F")

def _option_text(letter, options):
    idx = ord(letter) - ord("A")
    return options[idx] if 0 <= idx < len(options) else letter

def grade(question, user_answer):
    qtype = question.get("qtype")
    answer = question.get("answer") or ""
    user = user_answer or ""

    if qtype == "single":
        return normalize(user) == normalize(answer)
    if qtype == "multiple":
        return bool(_letters(user)) and set(_letters(user)) == set(_letters(answer))
    if qtype == "judge":
        return bool(normalize(user)) and normalize(user)[0] == normalize(answer)[0]
    if qtype == "blank":

        alts = [a for a in answer.split("|") if a.strip()]
        target = normalize(user)
        return bool(target) and target in [normalize(a) for a in alts]
    if qtype == "order":
        return bool(_letters(user)) and _letters(user) == _letters(answer)
    return None

def answer_display(question):
    qtype = question.get("qtype")
    answer = question.get("answer") or ""
    options = question.get("options") or []
    letters = _letters(answer)

    if qtype in ("single", "multiple"):
        parts = ["{}. {}".format(ch, _option_text(ch, options)) for ch in letters]
        return "；".join(parts) if parts else answer
    if qtype == "judge":
        return "正确" if normalize(answer).startswith("对") else "错误"
    if qtype == "order":
        seq = [_option_text(ch, options) for ch in letters]
        return " → ".join(seq) if seq else answer
    if qtype == "blank":
        alts = [a for a in answer.split("|") if a.strip()]

        shown = [a for a in alts if not any(a != b and b.startswith(a) for b in alts)]
        return " 或 ".join(shown)
    return answer
