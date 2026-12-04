"""Expand the seven Civil War scenes in the locally approved dialogue pack."""
from collections import defaultdict
import hashlib
import re
import struct

from build_voice import HERE, ROOT, TARGET, Pack, Image, load_json, save_json, loadarc, read, records, text_at, u32, format_text, encode, catalog, write
from pack_io import setbytes
from prepare import diffs, trim
from validate_regression import routes

VERSION = 'v20261204.4'
DIST = ROOT / ('release_' + VERSION)
PRIOR = ROOT / 'release_v20261204.3'
MASKS = (0, 1, 2048, 2049, 4096, 4097, 6144, 6145, 8191)
ORDER = [2041, 2042, 2043, 2046, 2047, 2044, 2045]
# All destinations are in the existing managed ranges. Some of the ranges
# share space with payloads displaced by this same directory update.
AREAS = [
    (0x1ae94000, 0x1aeac000, (2046, 2042)),
    (0x1aeb1800, 0x1aebf000, (2047,)),
    (0x1af00000, 0x1af0c000, (2044,)),
    (0x1af33000, 0x1af66800, (2041, 2043, 2045)),
]


def additions():
    result = defaultdict(list)
    next_id = 1001
    speakers = load_json(ROOT / 'civil_guard_prepared.json')['effective_civil']['speakers']
    for line in (HERE / 'civil_intermission_additions.txt').read_text(encoding='utf-8').splitlines():
        if not line:
            continue
        if line.startswith('['):
            match = re.fullmatch(r'\[(\d+) (전|후) (\d+) (.+)\]', line)
            key, phase, anchor, title = match.groups()
            block = dict(phase=phase, anchor=int(anchor), title=title, lines=[])
            result[int(key)].append(block)
            continue
        name, body = line.split('|', 1)
        text = format_text(name + '：' + body)
        block['lines'].append(dict(number=next_id, speaker=speakers[name], after=text))
        next_id += 1
    assert list(result) == ORDER
    assert all([block['phase'] for block in blocks] == ['전', '전', '후', '후'] for blocks in result.values())
    assert all(len(block['lines']) == 6 for blocks in result.values() for block in blocks)
    return result


def expand(blob, blocks, ledger, key):
    source = records(blob)
    prefix = u32(blob, 32)
    descriptors = [list(struct.unpack_from('<4I', blob, u32(blob, 52) + i * 16)) for i in range(u32(blob, 48))]
    assert descriptors[4][0] == descriptors[5][0] == 1
    opening, victory, next_event = [descriptors[n][2] for n in (4, 5, 6)]
    deploy = next(i for i in range(opening, victory) if source[i][0] == 0xca)
    result = next(i for i in range(victory, next_event) if source[i][0] == 0x67)
    exit_row = next(i for i in range(victory, next_event) if source[i][0] == 0xa1)
    names, count = u32(blob, 64), u32(blob, 80)
    strings = [text_at(blob, sid) for sid in range(names + count)]
    assert strings[-1] == b'' and u32(blob, 88) == count - 1
    history_count = u32(blob, 56)
    template = next(row for row in source if row[0] == 0x30 and row[13] == 0x100a8)
    insertions = {}
    added_records = []
    for block in blocks:
        anchor = ledger[block['anchor'] - 1]
        anchors = {loc['string_id'] for loc in anchor['locations'] if loc['chapter_key'] == key}
        (index,) = [i for i, row in enumerate(source) if row[0] == 0x30 and row[2] in anchors]
        # Do not cross deployment, combat callbacks or exit branches.
        assert (opening < index < deploy if block['phase'] == '전' else result < index < exit_row), (key, block, index)
        insertions[index] = []
        for j, line in enumerate(block['lines']):
            row = template.copy()
            row[1:6] = [history_count + len(added_records), len(strings), row[3], line['speaker'], 0]
            strings.append(encode(line['after']))
            insertions[index].append(row)
            added_records.append(dict(number=line['number'], after=line['after'],
                                      locations=[dict(chapter_key=key, string_id=row[2])],
                                      heading=block['title'] if j == 0 else '', phase=block['phase']))
    strings.append(b'')

    output, old_positions, targets, new_history = [], {}, {}, []
    for i, row in enumerate(source):
        targets[i] = len(output)
        for added in insertions.get(i, []):
            new_history.append(prefix + len(output))
            output.append(added)
        old_positions[i] = len(output)
        output.append(row.copy())
    targets[len(source)] = old_positions[len(source)] = len(output)
    for i, original in enumerate(source):
        row = output[old_positions[i]]
        for operand in ([6, 7] if row[0] == 0x90 else [7] if row[0] == 0x91 else []):
            delta = original[operand]
            signed = delta if delta < 0x80000000 else delta - 0x100000000
            if i + signed in targets:
                row[operand] = (targets[i + signed] - old_positions[i]) & 0xffffffff
            else:
                assert delta >= 0x80000000
    for descriptor in descriptors:
        if descriptor[0] == 1:
            descriptor[2] = targets[descriptor[2]]
    history = [u32(blob, u32(blob, 60) + i * 4) for i in range(history_count)]
    history = [h if h < prefix else prefix + old_positions[h - prefix] for h in history] + new_history
    command_start = u32(blob, 44)
    data = bytearray(blob[:command_start])

    def append(content):
        offset = len(data)
        data.extend(content)
        return offset

    append(b''.join(struct.pack('<24I', *row) for row in output))
    descriptor_start = append(b''.join(struct.pack('<4I', *row) for row in descriptors))
    history_start = append(struct.pack(f'<{len(history)}I', *history))
    pointers, pool, seen = [], bytearray(), {}
    for i, value in enumerate(strings):
        if i == names:
            seen = {}
        if value not in seen:
            seen[value] = len(pool)
            pool.extend(value + b'\0')
        pointers.append(seen[value])
    table = append(struct.pack(f'<{len(pointers)}I', *pointers))
    pool_start = append(pool)
    data.extend(bytes((-len(data)) % 4))
    fields = {4: len(data), 40: len(output), 52: descriptor_start, 56: len(history), 60: history_start,
              68: table, 76: pool_start, 80: len(strings) - names, 84: table + names * 4,
              88: len(strings) - names - 1, 92: pool_start + pointers[names], 108: len(data)}
    for field, value in fields.items():
        struct.pack_into('<I', data, field, value)
    # Verify old dialogue and old non-branch commands in the new blob, plus
    # history entries for every old and new dialogue box.
    parsed = records(data)
    for i, original in enumerate(source):
        now = parsed[old_positions[i]]
        jumps = [6, 7] if now[0] == 0x90 else [7] if now[0] == 0x91 else []
        assert all(now[field] == original[field] for field in range(24) if field not in jumps)
        for op in jumps:
            old_delta = struct.unpack('<i', struct.pack('<I', original[op]))[0]
            new_delta = struct.unpack('<i', struct.pack('<I', now[op]))[0]
            if i + old_delta in targets:
                assert old_positions[i] + new_delta == targets[i + old_delta]
            else:
                assert original[op] == now[op]
    for i, row in enumerate(parsed):
        if row[0] == 0x30:
            assert history[row[1]] == prefix + i
    assert all(text_at(data, i) == value for i, value in enumerate(strings))
    assert data[u32(blob, 28):command_start] == blob[u32(blob, 28):command_start]
    return bytes(data), added_records


def main():
    BASE_PATH = PRIOR / 'patcher/OGG_options.bin'
    assert hashlib.sha256(BASE_PATH.read_bytes()).hexdigest() == load_json(PRIOR / 'validation.json')['pack_sha256']
    pack = Pack(BASE_PATH)
    base_profiles = pack.profiles.copy()
    data = [bytearray(base) for _, _, base in pack.regions]
    dialogue = load_json(PRIOR / 'full_review.json')
    new_lines = additions()
    displaced, expanded, locations = {}, {}, {}
    with Image(pack, 8191, TARGET) as image, Image(pack, 0, TARGET) as base_image:
        archive, entries = loadarc(image, 14)
        for keys, offset, length in entries:
            if len(keys) == 1 and keys[0] in new_lines:
                displaced[keys[0]] = (offset, (read(base_image, offset, length), read(image, offset, length)))
        for key in ORDER:
            offset, (off, on) = displaced[key]
            off_updated, off_entries = expand(off, new_lines[key], dialogue, key)
            on_updated, on_entries = expand(on, new_lines[key], dialogue, key)
            assert off_entries == on_entries and len(off_updated) == len(on_updated)
            expanded[key] = (off_updated, on_updated)
            dialogue.extend(on_entries)
            locations[key] = dict(old_offset=offset, old_size=len(on), new_size=len(on_updated), dialogue_added=len(on_entries))
    ptr = {x['keys'][0]: archive['directory'] + 8 + 8 * x['index'] for x in archive['entries'] if x['keys'][0] in new_lines}

    def immutable_write(at, raw):
        end = at + len(raw)
        feature_sets = pack.features + [condition['edits'] for condition in pack.conditional]
        assert all(x >= end or x + len(b) <= at for es in feature_sets for x, b in es), hex(at)
        setbytes(pack.regions, data, at, raw)

    relocated_gates = []
    with Image(pack, 0, TARGET) as zero, Image(pack, 8191, TARGET) as full:
        for start, end, keys in AREAS:
            for variant, image in enumerate((zero, full)):
                free = bytearray(read(image, start, end - start))
                for offset, variants in displaced.values():
                    raw = variants[variant]
                    low, high = max(start, offset), min(end, offset + len(raw))
                    if low < high:
                        assert free[low-start:high-start] == raw[low-offset:high-offset]
                        free[low-start:high-start] = bytes(high - low)
                assert not any(free), (hex(start), hex(end), variant)
            for at, raw in pack.features[0]:
                if at < end and at + len(raw) > start:
                    assert any(offset <= at and at + len(raw) <= offset + len(variants[0]) for offset, variants in displaced.values())
            pack.features[0] = trim(pack.features[0], start, end)
            cursor = start
            for key in keys:
                blob, with_story = expanded[key]
                assert cursor + len(blob) <= end, (key, hex(cursor), len(blob), hex(end))
                immutable_write(cursor, blob)
                relocated_gates.extend(diffs(cursor, blob, with_story))
                locations[key]['new_offset'] = cursor
                assert struct.unpack('<II', read(zero, ptr[key], 8)) == (locations[key]['old_offset'] - archive['directory'], locations[key]['old_size'])
                immutable_write(ptr[key], struct.pack('<II', cursor - archive['directory'], len(blob)))
                cursor = (cursor + len(blob) + 2047) & ~2047
    pack.features[0] = sorted(pack.features[0] + relocated_gates)
    pack.regions = [(a, o, bytes(b)) for (a, o, _), b in zip(pack.regions, data, strict=True)]
    pack.profiles = catalog(pack)
    pack.legacy.update(base_profiles)
    assert len(pack.legacy) < 131072
    DIST.mkdir(exist_ok=True)
    path = DIST / 'patcher/OGG_options.bin'
    write(pack, path)
    reloaded = Pack(path)
    previous = Pack(BASE_PATH)
    for mask in MASKS:
        with Image(reloaded, mask, TARGET) as image, Image(previous, mask, TARGET) as prior:
            left, right = loadarc(prior, 14)[1], loadarc(image, 14)[1]
            units = loadarc(image, 13)[1]
            assert loadarc(prior, 13)[1] == units
            for (old_keys, old_at, old_n), (keys, at, n) in zip(left, right, strict=True):
                assert old_keys == keys
                if keys[0] in expanded:
                    assert read(image, at, n) == expanded[keys[0]][mask & 1]
                    assert all(end <= at or start >= at + n for start, end in
                               [(x, x + size) for _, x, size in right + units if x != at])
                else:
                    assert (old_at, old_n) == (at, n) and read(prior, old_at, old_n) == read(image, at, n)
    assert len(dialogue) == 1168 and {x['number'] for x in dialogue} == set(range(1, 1169))
    validation = dict(passed=True, version=VERSION, pack_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                      pack_size=path.stat().st_size, total_unique=1168, total_placements=1247, added=168,
                      scenes=14, chapter_order=ORDER, expanded=locations, previous_profiles=len(pack.legacy),
                      routes=routes(reloaded), original_commands_and_history_preserved=True,
                      option_masks_checked=MASKS, live_playthrough=False)
    save_json(DIST / 'full_review.json', dialogue)
    save_json(DIST / 'validation.json', validation)
    print('Seven chapters, 14 before/after scenes and 168 new dialogue boxes', flush=True)
    print([(key, locations[key]['new_size'], hex(locations[key]['new_offset'])) for key in ORDER], flush=True)


if __name__ == '__main__':
    main()
