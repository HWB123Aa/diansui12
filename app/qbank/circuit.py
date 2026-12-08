from . import (circuit_base, circuit_expand, circuit_expand2, circuit_expand3,
               circuit_expand4, circuit_expand5, circuit_expand6, circuit_more,
               circuit_practice)

SUBJECT = "电路分析基础"

def _merge(parts):
    chapters = {}
    order = []
    for blocks in parts:
        for name, items in blocks:
            if name not in chapters:
                chapters[name] = []
                order.append(name)
            chapters[name].extend(items)
    return [(name, chapters[name]) for name in order]

def build():
    blocks = _merge([
        circuit_base.blocks(),
        circuit_more.blocks(),
        circuit_practice.blocks(),
        circuit_expand.blocks(),
        circuit_expand2.blocks(),
        circuit_expand3.blocks(),
        circuit_expand4.blocks(),
        circuit_expand5.blocks(),
        circuit_expand6.blocks(),
    ])
    return SUBJECT, [name for name, _items in blocks], blocks
