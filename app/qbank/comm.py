def build():
    from . import comm_new, comm_more, comm_more2
    blocks = [[name, list(items)] for name, items in comm_new.blocks()]
    for mod in (comm_more, comm_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "通信原理", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
