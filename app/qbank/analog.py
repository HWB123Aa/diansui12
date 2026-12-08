from . import (analog_base, analog_chapters, analog_expand, analog_expand2, analog_expand3,
               analog_chapters2, analog_expand4, analog_expand5, analog_expand6,
               analog_more)

SUBJECT = "模拟电子技术"

ALIAS = {
    "二极管与整流": "二极管与整流电路",
    "三极管放大": "三极管小信号放大",
    "运放与滤波": "运算放大电路",
    "综合应用": "有源滤波与综合",
}

def _merge(parts):
    chapters = {}
    seq = []
    for blocks in parts:
        for name, items in blocks:
            name = ALIAS.get(name, name)
            if name not in chapters:
                chapters[name] = []
                seq.append(name)
            chapters[name].extend(items)
    return [(name, chapters[name]) for name in seq]

def build():
    blocks = _merge([
        analog_base.blocks(),
        analog_more.blocks(),
        analog_expand.blocks(),
        analog_expand2.blocks(),
        analog_expand3.blocks(),
        analog_expand4.blocks(),
        analog_expand5.blocks(),
        analog_expand6.blocks(),
        analog_chapters.blocks(),
        analog_chapters2.blocks(),
    ])
    return SUBJECT, [name for name, _items in blocks], blocks
