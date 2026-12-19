"""Run the chapter-four recovery scene before the battle map fades out."""
import hashlib
import shutil
import struct

from build_voice import ROOT, TARGET, Pack, Image, loadarc, read, records, u32
from build_voice import catalog, write, save_json
from prepare import Author
from story_consistency_logo import guarded_block

VERSION = 'v20261205.1'
DIST = ROOT / ('release_' + VERSION)
PRIOR = ROOT / 'release_v20261205'


def relocate(blob, _mask):
    rows = records(blob)
    start, end = guarded_block(blob, (55, 7))
    destination = next(i for i, row in enumerate(rows)
                       if row[0] == 0x6d and rows[i + 1][0] == 0x67)
    assert destination == 496 and (start, end) == (617, 633)
    assert (rows[end][0], rows[end][2]) == (0xa1, 4)
    assert [r[2] for r in rows[start:end] if r[0] == 0xca] == [33, 32]
    assert any(r[0] == 0x25 for r in rows[destination:start])
    return move_recruitment(blob, rows, (55, 7), destination)


def move_recruitment(blob, rows, flag, destination):
    start, end = guarded_block(blob, flag)
    assert destination < start and rows[end][0] == 0xa1
    order = [*range(destination), *range(start, end),
             *range(destination, start), *range(end, len(rows))]
    position = {old: new for new, old in enumerate(order)}
    position[len(rows)] = len(rows)

    def branch_target(origin, target):
        assert target != destination, ('branch bypasses recruitment', origin, target)
        if start <= origin < end and target == end:
            return position[destination]
        if not start <= origin < end and start <= target < end:
            assert target == start
            return position[end]
        return position[target]

    out = bytearray(blob)
    for new, old in enumerate(order):
        row = rows[old].copy()
        fields = (6, 7) if row[0] == 0x90 else (7,) if row[0] == 0x91 else ()
        for field in fields:
            if row[field] < 0x80000000:
                row[field] = (branch_target(old, old + row[field]) - new) & 0xffffffff
        struct.pack_into('<24I', out, u32(blob, 44) + new * 96, *row)

    descriptor_base = u32(blob, 52)
    references = {r[2] for r in rows if r[0] == 0x2f}
    kinds = {u32(blob, descriptor_base + index * 16) for index in references} - {0}
    assert len(kinds) == 1
    for i in range(u32(blob, 48)):
        offset = descriptor_base + 16 * i
        if u32(blob, offset) in kinds:
            old = u32(blob, offset + 8)
            assert not (i in references and start <= old < end), (i, old, flag)
            struct.pack_into('<I', out, offset + 8, position[old])
    prefix = u32(blob, 32)
    for i in range(u32(blob, 56)):
        offset = u32(blob, 60) + 4 * i
        old = u32(blob, offset)
        if old >= prefix:
            struct.pack_into('<I', out, offset, prefix + position[old - prefix])

    fixed = records(out)
    begin, finish = guarded_block(out, flag)
    assert (begin, finish) == (destination, position[destination])
    assert begin + 1 + fixed[begin + 1][7] == finish
    assert fixed[finish:finish + 6] == rows[destination:destination + 6]
    assert fixed[position[end]:position[end] + 2] == rows[end:end + 2]
    assert all(fixed[position[i]][2:] == row[2:] for i, row in enumerate(rows)
               if row[0] not in (0x90, 0x91))
    return bytes(out), {'old_rows': [start, end], 'new_rows': [begin, finish]}


def main():
    old = Pack(PRIOR / 'patcher/OGG_options.bin')
    author = Author(old)
    with Image(old, 8191, TARGET) as image:
        _, entries = loadarc(image, 14)
        _, offset, size = next(entry for entry in entries if 2050 in entry[0])
    notes = author.component(offset, size, relocate)
    pack = author.finish()
    pack.legacy.update(old.profiles)
    pack.profiles = catalog(pack)
    target = DIST / 'patcher/OGG_options.bin'
    write(pack, target)
    new = Pack(target)
    for mask in (0, 1, 4096, 4097, 8190, 8191):
        with Image(old, mask, TARGET) as previous, Image(new, mask, TARGET) as current:
            archive = loadarc(previous, 14)
            assert archive == loadarc(current, 14)
            _, selected, length = next(entry for entry in archive[1] if 2050 in entry[0])
            actual = read(current, selected, length)
            before = read(previous, selected, length)
            assert (selected == offset) == bool(mask & 1)
            assert actual == (relocate(before, mask)[0] if selected == offset else before)
    source = DIST / 'local_source'
    (source / 'src').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PRIOR / 'local_source/build.ps1', source / 'build.ps1')
    path = PRIOR / 'local_source/src/OggOptionsPatcher.cs'
    code = path.read_text(encoding='utf-8-sig')
    assert code.count('const string Version = "v20261205";') == 1
    (source / 'src/OggOptionsPatcher.cs').write_text(code.replace('"v20261205"', f'"{VERSION}"'), encoding='utf-8')
    metadata = dict(version=VERSION, sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                    options=13, profiles=len(pack.profiles))
    save_json(source / 'patch-data.json', metadata)
    save_json(DIST / 'validation.json', dict(passed=True, scene=notes[0],
              offset=offset, size=size, sampled_profiles=6, **metadata))
    print(notes)


if __name__ == '__main__':
    main()
