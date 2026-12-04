"""Rewrite the authored LOGO strings while preserving the released scenario code."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'option_recruit_balance'))
from build import catalog, write
from prepare import Author
from census import normalize, loadarc, read, records, text_at, decode, TARGET
from inspect_iso import u32
from layout import PROTECTED, format_text
from logo import rebuild, encode
from pack_io import Pack, Image

SCENE_REVISION = '--scene-fixes' in sys.argv
VERSION = 'v20261204.3' if SCENE_REVISION else 'v20261204.1'
DIST = ROOT / ('release_' + VERSION)
AUDIT = DIST if SCENE_REVISION else HERE
BASE = ROOT / 'release_v20261204/patcher/OGG_options.bin'
SCENE_LINES = {
    803: '린? 여긴 웬일이야? 설마 날 보러 온 건 아닐 테고.',
    804: '물론 아니지. 네 기체 기록은 봤다. 그 출력으로 용케 돌아왔더군.',
    805: '역시 봤구나. 그럼 다음엔 네가 뭐라 하기 전에 좀 얌전히 몰아 볼까.',
    815: '……젠가인가. 소피아는 무사한가? 길을 열어 준 뒤로는…… 기억이 없다.',
    817: '……무사하다고. 그래, 그 말부터 듣고 싶었다.',
    819: '알았다. 검을 거두마. 이 길은 나도 지키겠다.',
}
MASKS = [0, 1, 4, 128, 512, 2048, 2049, 4096, 4097, 6144, 8191]

# Keep short phrases together where a break would sound like a pause in
# the wrong place. The generic formatter still checks font width and bytes.
PROTECTED.extend([
    '그 애', '저 애', '그 말', '내 쪽', '네 쪽', '그 뒤', '그 앞',
    '계셔 주세요', '봐 주세요', '봐 줘', '해 주세요', '해 줘', '보내 주세요',
    '열어 주세요', '기다려 주세요', '말해 줘', '알아 봐',
    '할 수', '갈 수', '볼 수', '쓸 수', '줄 알았어', '줄 알았는데',
    '못 했네', '못 했어', '안 들리면', '안 들렸어', '안 들렸네',
    '마오 사장', '가루인 대령', '레피나 함장', '테츠야 함장', '숀 부장님',
])


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def editorial_work():
    old_dir = ROOT / 'option_recruit_balance'
    before = load_json(old_dir / 'census_before.json')
    ledger = load_json(old_dir / 'full_review.json')['entries']
    drafts = {}
    for path in sorted(HERE.glob('[0-9]*-[0-9]*.txt')):
        for line in path.read_text(encoding='utf-8').splitlines():
            number, body = line.split(' ', 1)
            assert int(number) not in drafts
            drafts[int(number)] = body
    assert set(drafts) == set(range(1, 1001)) and len(ledger) == 1000
    if SCENE_REVISION:
        drafts.update(SCENE_LINES)
    edits, audit, errors = {}, [], []
    for number, entry in enumerate(ledger, 1):
        prior = [normalize(text) for text in entry['after']]
        prefix = prior[0].split('：', 1)[0] + '：' if '：' in prior[0] else ''
        assert all(line.startswith(prefix) for line in prior)
        try:
            text = format_text(prefix + drafts[number])
            assert normalize(text) not in prior
        except (AssertionError, KeyError, UnicodeError) as exc:
            errors.append((number, str(exc), drafts[number]))
            continue
        edits[entry['id']] = (prior, encode(text))
        audit.append(dict(number=number, before=prior, after=text, locations=entry['locations']))
    if errors:
        for number, message, body in errors:
            print(number, message, body)
        raise ValueError(f'{len(errors)} editorial lines need correction')
    return before, edits, audit


def compose(before, edits):
    assert hashlib.sha256(BASE.read_bytes()).hexdigest() == 'e67ab9165fcd1504b2481db5de385de616e97a8e88740b2c86dbbe31373b3fde'
    old = Pack(BASE)
    author = Author(old)
    sizes = {}
    replacements = {}
    allocations = []
    with Image(old, 8191, TARGET) as game:
        for slot in (13, 14):
            _, entries = loadarc(game, slot)
            allocations.extend((at, at + length) for _, at, length in entries)
    for script in before['scripts']:
        authored = script['authored']
        if not authored:
            continue
        at, allocation = script['offset'], script['size']
        by_id = {}
        for item in authored:
            editspec = edits[item['uid']]
            sid = item['string_id']
            assert sid not in by_id or by_id[sid] == editspec
            by_id[sid] = editspec
        replacements[at] = by_id
        sector_end = (at + allocation + 2047) & ~2047
        if script['keys'] == [2037]:
            # The neighboring resources start after this sector. Take only the
            # verified zero padding and keep all existing managed ranges.
            assert at + allocation < sector_end
            assert all(start == at or end <= at + allocation or start >= sector_end for start, end in allocations)
            padding = sector_end - at - allocation
            assert read(author.zero, at + allocation, padding) == bytes(padding)
            for bit in range(old.count):
                for start, data in old.features[bit]:
                    assert start >= sector_end or start + len(data) <= at + allocation
            for condition in old.conditional:
                assert all(start >= sector_end or start + len(data) <= at + allocation for start, data in condition['edits'])
            allocation += padding

        def replace_strings(blob, mask):
            assert blob[:4] == b'LOGO'
            original_size = u32(blob, 4)
            assert 0 < original_size <= allocation
            for sid, (prior, new) in by_id.items():
                assert normalize(decode(text_at(blob, sid))) in prior, (script['keys'], sid, mask)
            updated, _ = rebuild(blob, string_overrides={sid: spec[1] for sid, spec in by_id.items()})
            if len(updated) > allocation:
                raise ValueError(f"{script['keys']} at {at:#x}: {len(updated)} > {allocation}")
            assert records(updated) == records(blob)
            for count_at, offset_at, stride in [(48, 52, 16), (56, 60, 4)]:
                assert u32(updated, count_at) == u32(blob, count_at)
                length = u32(blob, count_at) * stride
                start = u32(blob, offset_at)
                changed = u32(updated, offset_at)
                assert updated[changed:changed + length] == blob[start:start + length]
            for sid in range(u32(blob, 64) + u32(blob, 80)):
                expected = by_id[sid][1] if sid in by_id else text_at(blob, sid)
                assert text_at(updated, sid) == expected
            assert sizes.get(at, len(updated)) == len(updated), (at, mask, len(updated), sizes.get(at))
            sizes[at] = len(updated)
            return updated.ljust(allocation, b'\x00'), {}

        author.component(at, allocation, replace_strings)

    with Image(old, 8191, TARGET) as game:
        archive, _ = loadarc(game, 14)
    directory = archive['directory']
    for entry in archive['entries']:
        position = directory + 8 + entry['index'] * 8
        relevant = read(author.zero, position, 8)
        edits_at_position = [data for condition in old.conditional for at, data in condition['edits'] if at == position]
        target_offsets = {directory + u32(relevant)}
        slots = [bit for bit, feature in enumerate(old.features) if any(at < position + 8 and at + len(data) > position for at, data in feature)]
        for bit in slots:
            with Image(old, 1 << bit, TARGET) as game:
                target_offsets.add(directory + u32(read(game, position, 8)))
        for data in edits_at_position:
            assert len(data) == 8
            target_offsets.add(directory + u32(data))
        if not target_offsets.intersection(sizes):
            continue

        def update_size(data, mask):
            offset, prior = struct.unpack('<II', data)
            return struct.pack('<II', offset, sizes.get(directory + offset, prior)), {}

        author.component(position, 8, update_size)
        for condition in author.p.conditional:
            condition['edits'] = [(at, update_size(data, 0)[0] if at == position else data) for at, data in condition['edits']]

    new = author.finish()
    placements = 0
    seen = set()
    for mask in MASKS:
        with Image(old, mask, TARGET) as prior, Image(new, mask, TARGET) as current:
            _, previous = loadarc(prior, 14)
            _, updated = loadarc(current, 14)
            assert len(previous) == len(updated)
            for (keys, at, n), (keys2, at2, n2) in zip(previous, updated):
                assert keys == keys2 and at == at2
                ob = read(prior, at, n)
                nb = read(current, at, n2)
                if at not in sizes:
                    assert ob == nb
                    continue
                assert n2 == sizes[at] == u32(nb, 4)
                assert records(ob) == records(nb)
                changed = replacements[at]
                for sid in range(u32(ob, 64) + u32(ob, 80)):
                    assert text_at(nb, sid) == (changed[sid][1] if sid in changed else text_at(ob, sid))
                placements += len(changed)
                seen.add(at)
    assert seen == set(sizes)
    new.legacy.update(old.profiles)
    new.profiles = catalog(new)
    if SCENE_REVISION:
        for revision in ('v20261204.1', 'v20261204.2'):
            previous_pack = ROOT / f'release_{revision}/patcher/OGG_options.bin'
            if not previous_pack.is_file():
                continue
            previous = Pack(previous_pack)
            for digest, mask in previous.profiles.items():
                assert digest not in new.profiles or new.profiles[digest] == mask
            new.legacy.update(previous.profiles)
    assert len(new.legacy) < 131072
    assert old.options == new.options and old.source_sha == new.source_sha
    assert [(a, b) for a, b, _ in new.regions] == [(a, b) for a, b, _ in old.regions]
    return new, dict(script_variants=len(sizes), masked_string_checks=placements, representative_masks=MASKS,
                     commands_and_history_equal=True, base_and_options_preserved=True, older_profiles=len(new.legacy))


def main():
    before, edits, audit = editorial_work()
    print(f'{len(audit)} authored utterances encoded', flush=True)
    pack, validation = compose(before, edits)
    path = DIST / 'patcher/OGG_options.bin'
    write(pack, path)
    persisted = Pack(path)
    assert persisted.profiles == pack.profiles and persisted.legacy == pack.legacy
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    validation.update(passed=True, version=VERSION, pack_sha256=digest, pack_size=path.stat().st_size,
                      rewritten=len(audit), authored_placements=before['authored_instances'], live_playthrough=False)
    save_json(AUDIT / 'validation.json', validation)
    rows = [f'OG외전 {VERSION} 추가 대사 전면 교정', f'v20261204 → {VERSION} | 1,000종 / 1,079곳', '추가 시나리오 스포일러 포함', '']
    for item in audit:
        locations = ', '.join(f"{loc['chapter_key']}:{loc['string_id']}" for loc in item['locations'])
        rows += [f"{item['number']:04d}. {locations}", '이전  ' + ' / '.join(item['before']), '수정']
        rows += ['  ' + line.replace('　', ' ') for line in item['after'].split('@')]
        rows.append('')
    (DIST / '추가대사_전수검토_스포일러.txt').write_text('\n'.join(rows), encoding='utf-8-sig')
    save_json(AUDIT / 'full_review.json', audit)
    print(json.dumps(validation, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
