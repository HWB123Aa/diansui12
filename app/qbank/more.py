CHAPTER_ALIAS = {
    "数字电子基础": "逻辑门电路与电气特性",
    "数制与逻辑": "数制与编码",
    "编码与化简": "逻辑代数与化简",
}

CHAPTER_ORDER = [
    "数制与编码",
    "逻辑代数与化简",
    "逻辑门电路与电气特性",
    "逻辑门与组合逻辑",
    "触发器与时序",
    "计数器与寄存器",
    "脉冲与整形",
    "数模与模数转换",
    "半导体存储器与可编程逻辑",
    "综合应用",
]

def build_digital():
    from . import digital_more, digital_more2, digital_more3, digital_new, digital_new2, digital_new3
    blocks = {name: [] for name in CHAPTER_ORDER}
    for module in (digital_new, digital_new2, digital_new3, digital_more, digital_more2, digital_more3):
        for name, items in module.blocks():
            blocks[CHAPTER_ALIAS.get(name, name)].extend(items)
    return ("数字电子技术", list(CHAPTER_ORDER),
            [(name, blocks[name]) for name in CHAPTER_ORDER if blocks[name]])
