"""Adjust only option 7's highest two weapon upgrade price grades."""
from pathlib import Path
import hashlib
import shutil
import struct

from fix_campaign_recruitment import ROOT, TARGET, Pack, Image, Author, catalog, write, save_json
from inspect_iso import inventory, read
from runtime_helpers import ram
from story_vm import CPU

PRIOR = ROOT / 'release_v20261205.2'
VERSION = 'v20261205.3'
DIST = ROOT / ('release_' + VERSION)
STEPS = (1600, 1600, 1920, 3200, 3200)
REDUCED = (*STEPS[:3], 2880, 2880)
STOCK = (2000, 3000, 5000, 6500, 7500)


def table(steps):
    return struct.pack('<80I', *(step * level for step in steps for level in range(16)))


def main():
    old = Pack(PRIOR / 'patcher/OGG_options.bin')
    with Image(old, 64, TARGET) as image:
        elf = next(item for item in inventory(image) if item['name'].startswith('SLPS_'))
        data = read(image, elf['offset'], elf['size'])
    relative = data.find(table(STEPS))
    assert relative == 0x2f2950 - 0x100000 + 0x180
    offset = elf['offset'] + relative
    author = Author(old)

    def repair(original, mask):
        assert original == table(STEPS if mask & 64 else STOCK)
        return (table(REDUCED) if mask & 64 else original), {}

    author.component(offset, 320, repair, [6])
    pack = author.finish()
    pack.options[6] = (old.options[6][0], '0·1등급 88,000 / 2등급 105,600 / 3·4등급 158,400 (10단계 누적)')
    pack.legacy.update(old.profiles)
    pack.profiles = catalog(pack)
    result = DIST / 'patcher/OGG_options.bin'
    write(pack, result)
    checked = Pack(result)
    for mask in (0, 64, 8191):
        with Image(checked, mask, TARGET) as new, Image(old, mask, TARGET) as prior:
            for (at, _, _), before, after in zip(checked.regions, prior.data, new.data):
                if before == after:
                    continue
                assert mask & 64
                start = offset + 192 - at
                assert start >= 0 and before[:start] == after[:start] and before[start+128:] == after[start+128:]
        cpu = CPU(ram(checked, mask))
        for tier, step in enumerate(REDUCED if mask & 64 else STOCK):
            for level in range(1, 16):
                cpu.r[2], cpu.r[3], cpu.r[16] = tier, level, 0
                cpu.run(0x26c7e8, stop=0x26c828)
                assert cpu.r[16] == step * level * (level + 1) // 2
    prices = struct.unpack_from('<64I', ram(checked, 8191), 0x2f25d0)
    costs = [list(prices[i:i+16]) for i in range(0,64,16)]
    source = DIST / 'local_source'
    (source / 'src').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PRIOR / 'local_source/build.ps1', source / 'build.ps1')
    code = (PRIOR / 'local_source/src/OggOptionsPatcher.cs').read_text(encoding='utf-8-sig')
    assert code.count('const string Version = "v20261205.2";') == 1
    (source / 'src/OggOptionsPatcher.cs').write_text(code.replace('"v20261205.2"', f'"{VERSION}"'), encoding='utf-8')
    metadata = dict(version=VERSION, sha256=hashlib.sha256(result.read_bytes()).hexdigest(),
                    options=13, profiles=len(pack.profiles))
    save_json(source / 'patch-data.json', metadata)
    save_json(DIST / 'validation.json', dict(passed=True, native_weapon_cost_checks=225,
               weapon_per_level=list(REDUCED), unit_price_tables=costs, **metadata))
    print(costs)


if __name__ == '__main__':
    main()
