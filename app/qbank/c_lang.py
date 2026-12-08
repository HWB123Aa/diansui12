def build():
    from . import c_lang_new, c_lang_more, c_lang_more2
    blocks = [[name, list(items)] for name, items in c_lang_new.blocks()]
    for mod in (c_lang_more, c_lang_more2):
        for name, items in mod.blocks():
            hit = False
            for block in blocks:
                if block[0] == name:
                    block[1].extend(items)
                    hit = True
                    break
            if not hit:
                blocks.append([name, list(items)])
    return "C语言程序设计", [b[0] for b in blocks], [(b[0], b[1]) for b in blocks]
