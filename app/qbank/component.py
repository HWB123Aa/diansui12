def build():
    from . import component_more2, component_new, component_more
    blocks = [[name, list(items)] for name, items in component_new.blocks()]
    for mod in (component_more, component_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "电子元器件与工艺", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
