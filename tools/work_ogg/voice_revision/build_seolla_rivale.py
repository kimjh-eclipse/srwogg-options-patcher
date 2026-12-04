"""Port Seolla and the allied Rivale from the verified public OGs profile."""
import hashlib
import struct

from build_voice import ROOT, TARGET, Pack, Image, load_json, save_json, catalog, write
from balance import record
from prepare import Author
from runtime_helpers import rawmaster, ram, machine
from catalog import u16, u32

VERSION = 'v20261205'
DIST = ROOT / ('release_' + VERSION)
PRIOR = ROOT / 'release_v20261204.4'
SOURCE = ROOT.parent / 'work_ogs/build/SRWOGS_K.iso'
OGS_KEYS = [4016, 4017, 4018]
OGG_KEYS = [3584, 3585, 3586]
SEOLLA_KEYS = [1126, 1127, 1302]
SHARED_OPTION = 32
ARCHIVES = ('SHARED.BIN', 'IM.BIN')


def unit_stats(row):
    return [u32(row), u16(row, 24), u16(row, 26), row[0x52], row[0x53]]


def plan(old):
    author = Author(old)
    notes = []
    allowed = {}
    for archive in ARCHIVES:
        with SOURCE.open('rb') as file:
            _, source = rawmaster(file, archive)
        with Image(old, 0, TARGET) as game:
            leaf, gaiden = rawmaster(game, archive)
        replacements = {}
        for key in SEOLLA_KEYS:
            at, initial = record(gaiden, 'Plot', 'PTbl', key, 148)
            _, original = record(source, 'Plot', 'PTbl', key, 148)
            assert gaiden.text(u16(initial, 4)) == source.text(u16(original, 4))
            assert gaiden.text(u16(initial, 4)) in ('제오라', 'ゼオラ')
            assert initial[0x6c:0x72] == bytes((6, 5, 7, 20, 2, 24))
            assert original[0x6c:0x72] == bytes((6, 9, 7, 3, 2, 24))
            assert original[0x72:0x78] == bytes((15, 10, 10, 10, 35, 60))
            desired = bytearray(initial)
            for field in (0x6d, 0x6f, 0x73, 0x75):
                desired[field] = original[field]
            replacements[at] = bytes(desired)

        at, gaiden_unit = record(gaiden, 'Unit', 'UTbl', 1792, 100)
        _, source_unit = record(source, 'Unit', 'UTbl', 1548, 100)
        assert 'リヴァーレ' in gaiden.text(u16(gaiden_unit, 12)) or '리바레' in gaiden.text(u16(gaiden_unit, 12))
        assert gaiden_unit[0x44:0x46] == source_unit[0x44:0x46]
        assert struct.unpack_from('<3H', gaiden_unit, 0x24) == tuple(OGG_KEYS)
        assert struct.unpack_from('<3H', source_unit, 0x24) == tuple(OGS_KEYS)
        assert unit_stats(source_unit) == [8300, 500, 2100, 7, 120]
        unit = bytearray(gaiden_unit)
        for start, length in [(0, 4), (0x18, 4), (0x52, 2)]:
            unit[start:start + length] = source_unit[start:start + length]
        replacements[at] = bytes(unit)

        for offset, desired in replacements.items():
            author.component(leaf['offset'] + offset, len(desired),
                             lambda prior, mask, desired=desired: (desired if mask & SHARED_OPTION else prior, {}), [5])
        allowed[archive] = replacements
        notes.append(dict(archive=archive, unit_before=unit_stats(gaiden_unit), unit_after=unit_stats(unit)))
    pack = author.finish()
    pack.options[5] = (pack.options[5][0], '다이젠가 8무장, 소울게인·워단·리바레 밸런스, 제오라 가속·번뜩임')
    pack.legacy.update(old.profiles)
    pack.profiles = catalog(pack)
    assert len(pack.legacy) < 131072
    return pack, allowed, notes


def verify(pack, old, replacements):
    counts = dict(master_comparisons=0, spirit_getters=0, unit_getters=0)
    base = ram(pack, 8191)
    for mask in (0, 1, 32, 33, 64, 96, 8191):
        with Image(old, mask, TARGET) as left, Image(pack, mask, TARGET) as right:
            for archive in ARCHIVES:
                _, previous = rawmaster(left, archive)
                _, current = rawmaster(right, archive)
                expected = bytearray(previous.b)
                if mask & SHARED_OPTION:
                    for at, value in replacements[archive].items():
                        expected[at:at+len(value)] = value
                assert expected == current.b
                counts['master_comparisons'] += 1
                if archive != 'SHARED.BIN' or mask not in (0, 8191):
                    continue
                vm = machine(base, current.b)
                for key in SEOLLA_KEYS:
                    _, row = record(current, 'Plot', 'PTbl', key, 148)
                    for index in range(6):
                        for routine, field in ((0x2727e0, 0x6c), (0x272730, 0x72), (0x272680, 0x78)):
                            assert vm.cpu.run(routine, [vm.master, key, index]) == row[field+index]
                            counts['spirit_getters'] += 1
                _, row = record(current, 'Unit', 'UTbl', 1792, 100)
                for routine, value in zip((0x276f40, 0x276ec0, 0x276d40, 0x276e40, 0x276dc0), unit_stats(row), strict=True):
                    assert vm.cpu.run(routine, [vm.master, 1792]) == value
                    counts['unit_getters'] += 1
    return counts


def main():
    path = PRIOR / 'patcher/OGG_options.bin'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == load_json(PRIOR / 'validation.json')['pack_sha256']
    prior = Pack(path)
    pack, edits, notes = plan(prior)
    output = DIST / 'patcher/OGG_options.bin'
    write(pack, output)
    reopened = Pack(output)
    counts = verify(reopened, prior, edits)
    result = dict(passed=True, version=VERSION, pack_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  option=6, profile_count=len(reopened.profiles), prior_profile_count=len(reopened.legacy),
                  verified=counts, changes=notes)
    save_json(DIST / 'validation.json', result)
    print(notes[0])
    print(counts)


if __name__ == '__main__':
    main()
