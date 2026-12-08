def build():
    from . import sensor_new, sensor_more
    blocks = [[name, list(items)] for name, items in sensor_new.blocks()]
    for name, items in sensor_more.blocks():
        hit = False
        for block in blocks:
            if block[0] == name:
                block[1].extend(items)
                hit = True
                break
        if not hit:
            blocks.append([name, list(items)])
    return "传感器与检测技术", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
