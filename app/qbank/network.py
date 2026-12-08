def build():
    from . import network_new, network_more
    blocks = [[name, list(items)] for name, items in network_new.blocks()]
    for name, items in network_more.blocks():
        hit = False
        for block in blocks:
            if block[0] == name:
                block[1].extend(items)
                hit = True
                break
        if not hit:
            blocks.append([name, list(items)])
    return "计算机网络", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
