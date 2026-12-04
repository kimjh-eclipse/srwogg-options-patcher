"""Check the expanded events with the game's text, history and branch routines."""
from collections import defaultdict
import struct

from build_civil_intermission import DIST, ORDER, TARGET, Pack, Image, load_json, save_json, loadarc, read, records, u32, encode
from runtime_helpers import ram, rawmaster
from validate_civil_war import machine, walk
from story_scripts_25 import command


def main():
    pack = Pack(DIST / 'patcher/OGG_options.bin')
    ledger = load_json(DIST / 'full_review.json')
    new = defaultdict(dict)
    for item in ledger[1000:]:
        (location,) = item['locations']
        new[location['chapter_key']][location['string_id']] = item
    base = ram(pack, 8191)
    n_strings = n_history = n_events = n_scenarios = 0
    with Image(pack, 8191, TARGET) as image:
        _, master = rawmaster(image, 'SHARED.BIN')
        archives = {key: read(image, at, size) for keys, at, size in loadarc(image, 14)[1] for key in keys if key in ORDER}
    for key, successor in zip(ORDER, ORDER[1:] + [2034]):
        blob = archives[key]
        rows = records(blob)
        start = u32(blob, 52)
        opening, victory, after = [u32(blob, start + 16 * n + 8) for n in (4, 5, 6)]
        first_birth = next(i for i in range(opening, victory) if rows[i][0] == 0xca)
        vm = machine(base, master.b, blob)
        for i in range(u32(blob, 24)):
            event = list(struct.unpack_from('<24I', blob, u32(blob, 28) + i * 96))
            assert vm.op(event) == 10
            n_events += 1
        for row in rows:
            if row[0] != 0x30 or row[2] not in new[key]:
                continue
            line = new[key][row[2]]
            raw = encode(line['after'])
            vm.cpu.run(0x53ad00, [vm.ctx, 0, row[2]])
            assert bytes(vm.cpu.mem[vm.ctx+0x6c00:vm.ctx+0x6c00+len(raw)+1]) == raw + b'\0'
            n_strings += 1
            vm.cpu.run(0x53a1f0, [vm.ctx, row[1], 0, 0, 0], stop=0x53a244)
            index = vm.cpu.r[4] & 0xffffffff
            assert u32(blob, u32(blob, 36) + index * 96 + 8) == row[2]
            n_history += 1
        vm = machine(base, master.b, blob)
        vm.cpu.write(vm.ctx + 0x74cc, 0, 2)
        _, shown = walk(vm, blob, opening, stop=first_birth)
        expected = [sid for sid, line in new[key].items() if line['phase'] == '전']
        assert [sid for sid in shown if sid in new[key]] == expected
        n_scenarios += 1
        targets = [row[3] for row in rows[victory:after] if row[0] == 0x7a]
        for hostage_alive, enemies_alive, started in [(True, False, True), (True, True, True), (False, False, True), (True, False, False)]:
            vm = machine(base, master.b, blob)
            vm.cpu.write(vm.ctx + 0x74cc, 1, 2)
            vm.cpu.alive = {1996: hostage_alive, **{target: enemies_alive for target in targets}}
            if started:
                vm.op(command(0xba, 0x10071, 0, 0))
            next_stage, shown = walk(vm, blob, victory)
            success = hostage_alive and not enemies_alive and started
            assert next_stage == (successor - 2000 if success else None), (key, next_stage, targets)
            expected = [sid for sid, line in new[key].items() if line['phase'] == '후'] if success else []
            assert [sid for sid in shown if sid in new[key]] == expected
            n_scenarios += 1
    assert n_strings == n_history == 168 and n_scenarios == 35
    result = dict(passed=True, native_text_reads=n_strings, native_history_reads=n_history,
                  native_registrations=n_events, native_dialogue_flow_cases=n_scenarios,
                  full_pcsx2_playthrough=False)
    save_json(DIST / 'native_dialogue_verification.json', result)
    print(result)


if __name__ == '__main__':
    main()
