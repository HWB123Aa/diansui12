from . import (analog, c_lang, circuit, comm, component, data_struct, fill, mcu,
               measure, more, network, network_basic, sensor)

def _merge_fill(subject, blocks):
    extra = fill.blocks().get(subject)
    if not extra:
        return blocks
    blocks = [list(block) for block in blocks]
    for name, items in extra:
        for block in blocks:
            if block[0] == name:
                block[1].extend(items)
                break
        else:
            blocks.append([name, list(items)])
    return blocks

def build_bank():
    builders = [
        circuit.build, analog.build, more.build_digital, mcu.build,
        measure.build, comm.build, sensor.build, component.build,
        network.build, network_basic.build, c_lang.build, data_struct.build,
    ]
    result = []
    seen_stems = set()
    for builder in builders:
        subject, chapters, blocks = builder()
        blocks = _merge_fill(subject, blocks)
        clean_blocks = []
        for name, items in blocks:
            kept = []
            for item in items:
                stem = item["stem"]
                if stem in seen_stems:
                    continue
                seen_stems.add(stem)
                kept.append(item)
            if kept:
                clean_blocks.append({"name": name, "questions": kept})
        result.append({"subject": subject, "chapters": clean_blocks})
    return result
