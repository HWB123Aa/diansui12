def build():
    from . import measure_more2, measure_new, measure_more
    blocks = [[name, list(items)] for name, items in measure_new.blocks()]
    for mod in (measure_more, measure_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "电子测量与仪器", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
