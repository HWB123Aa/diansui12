def build():
    from . import network_basic_more, network_basic_more2, network_basic_new
    blocks = [[name, list(items)] for name, items in network_basic_new.blocks()]
    for mod in (network_basic_more, network_basic_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "计算机网络基础", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
