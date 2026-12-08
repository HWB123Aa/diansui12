def build():
    from . import data_struct_new, data_struct_more, data_struct_more2
    blocks = [[name, list(items)] for name, items in data_struct_new.blocks()]
    for mod in (data_struct_more, data_struct_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "数据结构", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
