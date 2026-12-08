import random
import re

def num(value, digits=3):
    if isinstance(value, int):
        return str(value)
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    text = ("{:." + str(digits) + "f}").format(value)
    return text.rstrip("0").rstrip(".")

def _shuffle(stem, options):
    opts = list(options)
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(stem))
    random.Random(seed).shuffle(opts)
    return opts

def _auto_wrongs(correct):
    match = re.match(r"^(-?[\d.]+)([A-Za-zΩμµ%/]+)$", correct)
    if match:
        value = float(match.group(1))
        unit = match.group(2)
        if abs(value) < 1e-9:
            values = (1, 2, 10)
        else:
            values = (value * 2, value / 2, value + 1)
        return ["{}{}".format(num(v, 3), unit) for v in values]
    if re.match(r"^[01]{4,}B$", correct):
        bits = correct[:-1]
        return [bits[:-1] + ("0" if bits[-1] == "1" else "1") + "B",
                bits[:-2] + ("00" if bits[-2:] == "11" else "11") + "B",
                bits[0] + bits[1:-1] + ("0" if bits[-1] == "1" else "1") + "B"]
    if re.match(r"^[0-9A-F]+H$", correct):
        value = int(correct[:-1], 16)
        return ["{:X}H".format(value + 1), "{:X}H".format(max(0, value - 1)),
                "{:X}H".format(value + 16)]
    if re.match(r"^-?\d+$", correct):
        value = int(correct)
        return [str(value + 1), str(value - 1), str(value * 2)]
    return []

def single(stem, correct, wrongs, why, tags):
    opts = [correct]
    for item in wrongs:
        if item and item not in opts:
            opts.append(item)
    if len(opts) < 4:
        for item in _auto_wrongs(correct):
            if len(opts) >= 4:
                break
            if item not in opts:
                opts.append(item)
    if len(opts) < 4:
        for item in ("条件不足", "无法确定", "以上都不对"):
            if len(opts) >= 4:
                break
            if item not in opts:
                opts.append(item)
    opts = _shuffle(stem, opts[:4])
    answer = chr(ord("A") + opts.index(correct))
    return {"qtype": "single", "stem": stem, "options": opts,
            "answer": answer, "analysis": why, "tags": tags}

def blank(stem, correct, why, tags):
    alias = correct
    match = re.match(r"^(-?[\d.]+)([A-Za-zΩμµ%/]+)$", correct)
    if match:
        alias = correct + "|" + match.group(1)
    return {"qtype": "blank", "stem": stem, "options": [],
            "answer": alias, "analysis": why, "tags": tags}

def calc(stem, correct, why, tags):
    return {"qtype": "calc", "stem": stem, "options": [],
            "answer": correct, "analysis": why, "tags": tags}

def judge(stem, ok, why, tags):
    return {"qtype": "judge", "stem": stem, "options": [],
            "answer": "对" if ok else "错", "analysis": why, "tags": tags}

def multi(stem, right, wrong, why, tags):
    opts = list(right) + list(wrong)
    opts = _shuffle(stem, opts)
    letters = "".join(chr(ord("A") + i) for i, item in enumerate(opts)
                      if item in right)
    return {"qtype": "multiple", "stem": stem, "options": opts,
            "answer": letters, "analysis": why, "tags": tags}

def short(stem, answer, why, tags):
    return {"qtype": "short", "stem": stem, "options": [],
            "answer": answer, "analysis": why, "tags": tags}

def _scramble_steps(stem, steps):
    count = len(steps)
    layout = list(range(count))
    if count < 2:
        return list(steps), layout
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(stem)) + count * 7919
    rng = random.Random(seed)

    for _ in range(20):
        rng.shuffle(layout)
        fixed = sum(1 for pos, idx in enumerate(layout) if pos == idx)
        if fixed * 2 <= count:
            break
    return [steps[i] for i in layout], layout

def order(stem, steps, why, tags):
    steps = list(steps)
    shown, layout = _scramble_steps(stem, steps)
    pos_of = {idx: pos for pos, idx in enumerate(layout)}
    answer = "".join(chr(ord("A") + pos_of[i]) for i in range(len(steps)))
    return {"qtype": "order", "stem": stem, "options": shown,
            "answer": answer, "analysis": why, "tags": tags}
