"""Audit the campaign archives and restore map-active recruitment."""
import hashlib
import itertools
import shutil

from fix_chapter4_exit import (
    ROOT, TARGET, Pack, Image, loadarc, read, records, u32,
    catalog, write, save_json, Author, guarded_block, move_recruitment,
)

VERSION = 'v20261205.2'
PRIOR = ROOT / 'release_v20261205.1'
DIST = ROOT / ('release_' + VERSION)
# Last map-active point of each successful battle, traced through the original
# ending events. Chapter 15 continues fighting after its first actor-clear.
ENDINGS = {
    2003: (3, (55, 6), 291, 0x6d),
    2004: (5, (60, 2), 448, 0x6d),
    2007: (8, (60, 3), 530, 0x6d),
    2014: (15, (60, 5), 951, 0x67),
    2017: (18, (60, 6), 586, 0x6d),
    2018: (19, (60, 7), 875, 0x6d),
    2019: (20, (61, 0), 911, 0x6d),
    2020: (21, (61, 1), 301, 0x6d),
    2021: (22, (61, 2), 604, 0x6d),
    2022: (23, (61, 3), 271, 0x6d),
    2023: (24, (61, 4), 624, 0x6d),
    2024: (25, (61, 5), 668, 0x6d),
    2026: (27, (61, 7), 693, 0x6d),
    2028: (29, (62, 1), 611, 0x6d),
    2029: (30, (62, 2), 725, 0x6d),
}


def masks_for(pack, low, high):
    def intersects(edits):
        return any(at < high and at + len(data) > low for at, data in edits)

    selection = sum(1 << bit for bit, edits in enumerate(pack.features) if intersects(edits))
    for cond in pack.conditional:
        if intersects(cond['edits']):
            selection |= cond['require'] | cond['forbid']
    bits = [1 << bit for bit in range(pack.count) if selection & (1 << bit)]
    return [sum(group) for size in range(len(bits) + 1)
            for group in itertools.combinations(bits, size)]


def archive_variants(pack, slot):
    with Image(pack, 8191, TARGET) as image:
        all_on, _ = loadarc(image, slot)
    with Image(pack, 0, TARGET) as image:
        all_off, _ = loadarc(image, slot)
    low = all_on['offset']
    high = max(a['directory'] + 8 + a['count'] * 8 for a in (all_on, all_off))
    variants = {}
    for mask in masks_for(pack, low, high):
        with Image(pack, mask, TARGET) as image:
            _, entries = loadarc(image, slot)
        for keys, offset, size in entries:
            if keys:
                variants.setdefault((offset, size), set()).update(keys)
    return variants


def census(pack):
    variants = archive_variants(pack, 14)
    recruits = {}
    unique = set()
    ca_count = 0
    for (offset, size), keys in variants.items():
        for mask in masks_for(pack, offset, offset + size):
            with Image(pack, mask, TARGET) as image:
                blob = read(image, offset, size)
            if blob[:4] != b'LOGO':
                continue
            digest = hashlib.sha256(blob).digest()
            if (offset, digest) in unique:
                continue
            unique.add((offset, digest))
            rows = records(blob)
            spawn = [(i, r[2], r[3]) for i, r in enumerate(rows) if r[0] == 0xca]
            ca_count += len(spawn)
            added = [r for r in spawn if r[1] in (32, 33)]
            if added:
                assert len(keys) == 1
                key = next(iter(keys))
                assert key in ENDINGS or key == 2050
                recruits.setdefault(key, {})[digest] = (offset, size, added)
    return recruits, dict(script_variants=len(unique), spawn_commands=ca_count)


def main():
    old = Pack(PRIOR / 'patcher/OGG_options.bin')
    recruits, inventory = census(old)
    assert set(recruits) == {*ENDINGS, 2050}
    author = Author(old)
    report = {}
    for key, (chapter, flag, anchor, opcode) in ENDINGS.items():
        locations = {(offset, size) for offset, size, _ in recruits[key].values()}
        assert len(locations) == 1, (key, locations)
        offset, size = next(iter(locations))

        def repair(blob, _mask):
            rows = records(blob)
            assert rows[anchor][0] == opcode
            start, end = guarded_block(blob, flag)
            assert all(start <= i < end for i, r in enumerate(rows)
                       if r[0] == 0xca and r[2] in (32, 33))
            return move_recruitment(blob, rows, flag, anchor)

        report[key] = dict(chapter=chapter, variants=author.component(offset, size, repair))

    pack = author.finish()
    pack.legacy.update(old.profiles)
    pack.profiles = catalog(pack)
    output = DIST / 'patcher/OGG_options.bin'
    write(pack, output)
    updated, after = census(Pack(output))
    assert updated[2050] == recruits[2050]
    assert set(updated) == set(recruits)
    for key, (_, _, anchor, _) in ENDINGS.items():
        variants = updated[key].values()
        assert len(variants) == len(recruits[key])
        lengths = {value['new_rows'][1] - anchor for value in report[key]['variants'].values()}
        assert len(lengths) == 1
        boundary = anchor + lengths.pop()
        assert all(all(anchor <= i < boundary for i, _, _ in spawns)
                   for _, _, spawns in variants)
    assert after == inventory

    source = DIST / 'local_source'
    (source / 'src').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PRIOR / 'local_source/build.ps1', source / 'build.ps1')
    code = (PRIOR / 'local_source/src/OggOptionsPatcher.cs').read_text(encoding='utf-8-sig')
    assert code.count('const string Version = "v20261205.1";') == 1
    (source / 'src/OggOptionsPatcher.cs').write_text(code.replace('"v20261205.1"', f'"{VERSION}"'), encoding='utf-8')
    metadata = dict(version=VERSION, sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                    options=13, profiles=len(pack.profiles))
    save_json(source / 'patch-data.json', metadata)
    save_json(DIST / 'validation.json', dict(passed=True, inventory=inventory, relocated=report,
                                           chapter4_preserved=True, **metadata))
    print(inventory, 'corrected original chapters', [item[0] for item in ENDINGS.values()])


if __name__ == '__main__':
    main()
