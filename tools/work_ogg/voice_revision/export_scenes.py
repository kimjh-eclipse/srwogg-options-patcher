"""Read the published dialogue back in scene order without modifying the ISO."""
from collections import Counter, defaultdict
from html import escape
import hashlib
import re
import struct
import sys
import unicodedata

from build_voice import AUDIT, HERE, ROOT, DIST, VERSION, Pack, Image, TARGET, loadarc, load_json, read, records, text_at, decode, u32
from validate_regression import rawmaster, machine, ram
from regional_five_policy import stage_base

if '--civil-intermissions' in sys.argv:
    from build_civil_intermission import VERSION, DIST
    AUDIT = DIST

ALL_ON = 8191
REGIONAL = set(range(2035, 2040))
CIVIL = set(range(2041, 2048))

# Titles here are editorial labels, keyed by the first changed dialogue box.
NATIVE = {
    437: ('전투 종료 후 · 시험기와 환장 무장 인계', '조기 입수 옵션 10을 켠 경우.'),
    439: ('전투 종료 후 · 시시오 블레이드와 추가 보급', '3화 추가 보급 옵션 3을 켠 경우.'),
    442: ('전투 종료 후 · 린의 착륙과 합류', '카이와 린이 시험 보고서 얘기를 나누고, 린이 휴케바인의 조종을 맡습니다.'),
    974: ('전투 종료 후 · 간략 보급 안내', '옵션 1을 끄고 옵션 3을 켠 경우.'),
    965: ('전투 종료 후 · 수리·보급장치 인계', '지원 장비 옵션 8을 켠 경우.'),
    967: ('전투 종료 후 · 가루인의 구조와 합류', '카이가 구조 신호의 주인공을 알아봅니다. 린은 생명 유지 장치 점검을 맡습니다.'),
    806: ('전투 종료 후 · 에키드나와 임시 휴전', '라미아가 라즈앙그리프의 신호를 확인합니다.'),
    814: ('전투 종료 후 · 워단과의 재회', '젠가와 레첼이 워단에게 소피아의 소식을 전합니다.'),
    797: ('텐잔의 구조', '류세이가 가리온의 움직임을 보고 조종사를 알아봅니다.'),
    803: ('린과 이름의 재회', '앞선 교신이 끝난 뒤, 이름이 린에게 말을 겁니다.'),
    732: ('미롱가 회수 보고', '본편 13화 지상 루트에 해당합니다. 교차 진행을 켜면 표시 17화.'),
    990: ('전투 종료 후 · 메키보스 구조', '테츠야가 인스펙터 기체를 확인하고, 무장 해제 뒤 구조를 제안합니다.'),
    999: ('블랙홀 캐논 정비 완료', '메키보스 구조 대화가 끝난 뒤 린이 정비 결과를 보고합니다.'),
    823: ('전투 종료 후 · 오우카와 스쿨 동료들', '라투니가 오우카의 목소리를 먼저 알아봅니다.'),
    829: ('스리사즈와 안사즈의 구조', '이어서 아라도와 오우카가 두 사람에게 퇴로를 열어 줍니다.'),
    840: ('워단의 점검과 오우카의 선택', '스쿨 쪽 구조를 마친 뒤 젠가가 워단에게 점검 결과를 알립니다.'),
    844: ('전투 종료 후 · 비안의 귀환', '레첼이 발시온의 조종사를 확인합니다.'),
    851: ('유리아와 지벨', '레첼이 레오나의 소식을 전하고, 지벨은 신병 보증을 요청합니다.'),
    861: ('토머스의 거래와 피난선 호위', '료우토가 토머스의 거래를 경계합니다. 뒤이어 퇴로를 맡을 인원이 정해집니다.'),
    869: ('전투 종료 후 · 잉그램과 SRX 팀', '류세이가 R-GUN 리바레를 확인합니다.'),
    876: ('아타드의 기억', '아타드가 잉그램을 추궁하고 비렛타와 마이가 접속을 막습니다.'),
    882: ('비안과 지벨의 지원', '잉그램 쪽 상황을 정리한 뒤 비안과 지벨이 맡을 위치를 확인합니다.'),
    884: ('전투 종료 후 · 아치볼드의 신병 인수', '레첼과 라이가 아치볼드를 마주합니다.'),
    892: ('전투 종료 후 · 레몬과 액셀렌의 첫 대화', '액셀렌이 흰 기체에 구조 교신을 보냅니다.'),
    907: ('잉그램의 지원과 두 자매의 귀환 약속', '같은 장면에서 잉그램이 지휘를 넘긴 뒤 레몬이 액셀렌에게 다시 말을 겁니다.'),
    910: ('류네와 비안, 레오나와 유리아', '가족과 옛 상관을 다시 만난 두 대화가 이어집니다.'),
    917: ('전투 종료 후 · 이글렛과 칠드런', '이글렛이 칠드런의 인계를 요구합니다.'),
    930: ('아타드와 마이, 레몬과 액셀렌', '아타드가 기억에 대한 도움을 청한 뒤 레몬과 액셀렌의 출격 전 점검 이야기가 이어집니다.'),
    329: ('잉그램과 SRX 팀의 정비 후 대화', '비렛타가 통제 신호의 원본을 요구합니다.'),
    340: ('오우카와 라투니의 당번표', '이어서 라투니와 스쿨 동료들이 오우카에게 휴식을 권합니다.'),
    319: ('전투 종료 후 · 발시온 개와 템페스트 구조', '카이가 발시온 개에 구조 교신을 보냅니다.'),
    938: ('전투 종료 후 · 아기하와 시카로그', '아기하가 구조선을 적으로 오인합니다.'),
    950: ('레몬과 액셀렌의 차 약속', '전투가 끝난 뒤 레몬이 휴게실에서 골랐던 차를 이야기합니다.'),
    958: ('전투 종료 후 · 비가지와 피난선', '비가지가 인스펙터 동료들이 왜 지구 쪽에 있는지 묻습니다.'),
    975: ('전투 종료 후 · 빈델과 라미아 구출대', '빈델이 부대 재편을 선언하자 레몬이 막아섭니다.'),
    984: ('라미아의 퇴로와 액셀렌의 약속', '이어서 빈델이 레몬과 액셀렌의 관계를 건드립니다.'),
    360: ('류네와 비안의 대화', '류네가 다시 아버지라고 불러도 되는지 묻습니다.'),
    368: ('라미아의 보고와 레몬의 답', '라미아가 임무 보고와 별개로 자기 뜻을 전합니다.'),
    376: ('추가 기체 정비 보고', '정비 옵션 9를 켠 경우.'),
    347: ('전투 종료 후 · 웬드로의 무장 해제', '메키보스와 인스펙터 동료들이 웬드로의 답을 기다립니다.'),
    963: ('전투 종료 후 · 길리엄과 빈델의 임시 공투', '공동의 위협에 대응하기 위한 조건을 정합니다.'),
    386: ('전투 뒤 논쟁 · 명령과 퇴로', '빈델과 웬드로가 지배에서 벗어난 병력을 보고, 길리엄이 철수 계획을 설명합니다.'),
    379: ('공투 조건 확정', '이어서 메키보스와 테츠야가 웬드로의 출격 조건을 정합니다.'),
    397: ('폴카를 둘러싼 대화 · 오우카와 스쿨', '오우카가 돌아온 자신의 일과 폴카의 처지를 겹쳐 봅니다.'),
    404: ('웬드로와 메키보스 · 내민 손', '웬드로가 패자에게 손을 내민 판단을 문제 삼습니다.'),
    448: ('미잘 저지 전 · 전이 현상 조사', '길리엄과 린이 전이 원인을 검토하고, 조사를 잠시 미룹니다.'),
    453: ('전투 종료 후 · 다섯 거점 분견 작전', '옵션 12를 켠 경우. 듀미너스를 추격하는 본대와 후방으로 나가는 분견대를 나눕니다.'),
    656: ('전투 장면 · 라울과 미즈호가 건넨 손', '레몬과 액셀렌이 라울 일행의 선택을 지지합니다.'),
    686: ('전투 중 별도 장면 · 비렛타의 기억', '같은 화의 별도 전투 이벤트에 들어가는 대사입니다.'),
    661: ('전투 종료 후 · 시빌워 사전 장면 5 · 히류 개', '옵션 1과 12를 켠 경우. 위원회가 인질을 내세워 하가네의 진입을 막으라고 요구합니다.'),
    677: ('시빌워 사전 장면 5 · 하가네', '장면이 하가네 함교로 전환됩니다. 히류 개 명의의 경고와 수송편의 구조 신호가 차례로 들어옵니다.'),
    409: ('최종전 초반 · 비안, 잉그램, 레몬', '세 사람이 슈우와 싸우는 이유를 밝힙니다.'),
    412: ('최종전 별도 교전 · 슈우의 응답', '별도 전투 대사 이벤트입니다. 앞의 세 대사 직후에 자동으로 이어지는 말로 배열하지 않았습니다.'),
    413: ('최종전 후 · 잉그램의 약속과 조사', '아야가 잉그램에게 전투 뒤에도 만날 수 있는지 묻습니다.'),
    420: ('최종전 후 · 류네와 비안, 형제의 조사', '류네가 돌아온 비안에게 말을 건넵니다. 이어 길리엄이 빈델과 웬드로에게 귀환 뒤 조사를 알립니다.'),
    429: ('최종전 후 · 신병 인계와 귀환', '조사 인계 뒤 오우카와 동료들, 레몬과 액셀렌, 린의 귀환 연구가 이어집니다.'),
}

# Appended to victory callbacks, so these need their own subheadings even
# though the engine invokes them in a single continuous callback.
REGIONAL_POST = {
    48: '전투 후 인터미션 · 시험장 구조와 정비 인계', 59: '시빌워 사전 장면 1 · 위원회의 신원 조사',
    123: '전투 후 인터미션 · 보급기지 인계', 135: '시빌워 사전 장면 2 · 가족들의 이송',
    784: '전투 후 인터미션 · 어스크레이들 회수 보고',
    199: '전투 후 인터미션 · 민간 항로 인계', 210: '시빌워 사전 장면 3 · 이동 통제 명령',
    287: '전투 후 인터미션 · 다섯 거점 인계', 302: '시빌워 사전 장면 4 · 맞지 않는 이송 기록',
}


def extract_blob(blob, chapter, by_sid, on_off):
    commands = records(blob)
    events = {}
    for i in range(u32(blob, 24)):
        event = struct.unpack_from('<24I', blob, u32(blob, 28) + 96 * i)
        events[event[3]] = (event[2], event[4])
    descriptors = {}
    for i in range(u32(blob, 48)):
        kind, _, target, _ = struct.unpack_from('<4I', blob, u32(blob, 52) + 16 * i)
        if kind == 1 and target < len(commands):
            descriptors[target] = i
    descriptors.setdefault(0, 0)
    starts = sorted(descriptors)
    gates = []
    for i, row in enumerate(commands[:-1]):
        next_row = commands[i + 1]
        if row[0] == 0x9a and row[2] in [0, 1] and row[3] == 0x800e and next_row[0] == 0x91 and next_row[2:5] == [0x800e, 0x8000, 0]:
            if 0 < next_row[7] < len(commands) - i:
                gates.append((i + 2, i + 1 + next_row[7], '옵션 1'))
    blocks = []
    for minimum, maximum in zip(starts, starts[1:] + [len(commands)]):
        desc = descriptors[minimum]
        event, turn = events.get(desc, (None, None))
        mode = next((r[3] for r in commands[minimum:minimum + 5] if r[0] == 0x79 and r[2] == 0x10018), None)
        deployment = next((i for i in range(minimum, maximum) if commands[i][0] == 0xca), maximum)
        lines = []
        for index in range(minimum, maximum):
            row = commands[index]
            if row[0] != 0x30 or row[2] not in by_sid:
                continue
            line = by_sid[row[2]]
            text = decode(text_at(blob, row[2]))
            assert text == line['after'], (chapter, row[2], text, line['after'])
            lines.append((index, line['number'], text, tuple(name for low, high, name in gates if low <= index < high)))
        if not lines:
            continue

        def category(index, number):
            if chapter not in REGIONAL | CIVIL:
                return NATIVE.get(number)
            if event == 28:
                return ('패배 분기 · 수송편을 잃었을 때', '승리 후 장면과 별개의 종료 분기입니다.')
            if turn in (2, 3, 4):
                return (f'전투 중 · {turn}턴 증원', '증원 발생 시 함교 방송.')
            if mode == 0 and index < deployment:
                return ('전투 전 인터미션 · 경보와 출격 명령', '')
            if mode == 0 and deployment < maximum:
                return ('전투 개시 · 작전 지시', '')
            if mode == 2 and chapter in REGIONAL:
                return ('전투 중 · 첫 전술 보고', '')
            if mode == 1:
                label = REGIONAL_POST.get(number)
                return (label, '옵션 1과 12를 함께 켠 경우.' if label.startswith('시빌워') else '') if label else None
            if chapter in CIVIL:
                names = list(dict.fromkeys(t.split('：', 1)[0] for _, _, t, _ in lines if '：' in t))
                return ('교전 설득 · ' + ' ↔ '.join(names), '해당 인물들이 교전할 때. 다른 교전 이벤트와 순서가 정해져 있지 않습니다.')

        current = None
        authored = {entry['number']: entry for entry in by_sid.values()}
        expanded_heading = ''
        if chapter in (2033, 2050) and lines[0][1] in (657, 659, 972):
            # These event functions contain consecutive portions of the same
            # conversation, not a separate victory or recruitment scene.
            assert blocks and lines[0][0] == blocks[-1]['lines'][-1]['row'] + 1
            current = blocks[-1]
        for index, number, text, options in lines:
            marker = category(index, number)
            added = authored[number]
            if added.get('heading'):
                expanded_heading = ('전투 전 · ' if added['phase'] == '전' else '전투 후 · ') + added['heading']
            if added.get('phase') and expanded_heading:
                marker = (expanded_heading, '')
            if current is None or marker and marker[0] != current['title']:
                title, context = marker or ('승리 직후 · 전투 종료 대사', '')
                order = 40 if event == 28 else 30 if mode == 1 and chapter in REGIONAL | CIVIL else 20 if phase_combat(event, mode, chapter) else 10
                if chapter == 2033:
                    order = {656: 10, 686: 20, 661: 30, 677: 30}.get(number, 10)
                if marker and current and chapter not in REGIONAL | CIVIL:
                    previous = current['lines'][-1]['row']
                    separation = sum(r[0] == 0x30 and r[2] not in by_sid for r in commands[previous + 1:index])
                    if separation:
                        context += f' 앞 장면과 이 장면 사이에 본편 대사 {separation}칸이 이어집니다.'
                current = dict(title=title, context=context, order=order, lines=[])
                blocks.append(current)
            if current['lines']:
                previous = current['lines'][-1]['row']
                gap = sum(r[0] == 0x30 and r[2] not in by_sid for r in commands[previous + 1:index])
            else:
                gap = 0
            if on_off and chapter in REGIONAL and '옵션 1' in options:
                option = '1번 필요'
            else:
                option = ''
            current['lines'].append(dict(row=index, number=number, text=text, gap=gap, option=option))
    return sorted(blocks, key=lambda block: block['order'])


def phase_combat(event, mode, chapter):
    return chapter in REGIONAL | CIVIL and (event is None or mode in (None, 2) or mode == 0 and event == 27)


CSS = '''
:root { color-scheme: light; --ink:#202633; --muted:#505a6c; --line:#dce1e8; --accent:#284f80; }
* { box-sizing:border-box; }
body { margin:0; color:var(--ink); background:#f6f7fa; font-family:"Malgun Gothic", "Nanum Gothic", sans-serif; line-height:1.65; }
main { max-width:1040px; padding:2rem clamp(1rem,4vw,3.5rem) 4rem; margin:auto; }
h1 { font-size:clamp(1.65rem,4vw,2.4rem); line-height:1.25; margin:0 0 .65rem; }
h2 { font-size:1.45rem; line-height:1.35; margin:0; }
h3 { font-size:1.03rem; margin:0 0 .5rem; color:var(--accent); }
a { color:var(--accent); }
p { margin:.45rem 0; }
.meta,.context,.gap { color:var(--muted); font-size:.91rem; }
.chapters { display:grid; grid-template-columns:repeat(auto-fit,minmax(230px,1fr)); gap:.35rem .8rem; margin:1rem 0; padding:0; }
.chapters a { display:block; background:white; border:1px solid var(--line); border-radius:.4rem; padding:.35rem .65rem; text-decoration:none; }
.chapters a:hover { text-decoration:underline; }
.chapter { background:white; border:1px solid var(--line); border-radius:.6rem; margin-top:1.45rem; padding:clamp(.8rem,3vw,1.7rem); scroll-margin-top:1rem; }
.chapter:target { border-color:var(--accent); }
.scene { border-top:1px solid var(--line); margin-top:1.1rem; padding-top:1rem; }
.context { margin-bottom:.65rem; }
.turn { display:grid; grid-template-columns:minmax(4.5rem,7.2rem) minmax(0,1fr); gap:.35rem 1rem; padding:.22rem 0; }
.speaker { font-weight:bold; overflow-wrap:anywhere; }
.line { min-width:0; }
.continued .line { padding-left:.6rem; border-left:2px solid var(--line); }
.flag { color:var(--muted); font-size:.77rem; margin-left:.4rem; white-space:nowrap; }
.gap { margin:.45rem 0; font-style:italic; }
summary { color:var(--accent); cursor:pointer; font-weight:bold; margin:.65rem 0; }
.back { font-size:.84rem; display:block; text-align:right; margin-top:1rem; }
@media(max-width:520px){ .turn{grid-template-columns:minmax(3.5rem,5rem) minmax(0,1fr); gap:.3rem .55rem;} }
@media print{ body,.chapter{background:white;} .chapter{break-before:page;border:0;} .turn{break-inside:avoid;} .back{display:none;} }
'''


def section(block):
    output = [f'<section class="scene"><h3>{escape(block["title"])}</h3>']
    if block['context']:
        output.append(f'<p class="context">{escape(block["context"])}</p>')
    for line in block['lines']:
        if line['gap']:
            output.append(f'<p class="gap">[사이에 본편 대사 {line["gap"]}칸]</p>')
        name, sep, text = line['text'].partition('：')
        if not sep:
            name, text = '', name
        body = '<br>'.join(escape(part.replace('　', ' ')) for part in text.split('@'))
        flag = f'<span class="flag">{line["option"]}</span>' if line['option'] else ''
        class_name = 'turn' if sep else 'turn continued'
        output.append(f'<div class="{class_name}" data-dialogue="{line["number"]}"><span class="speaker">{escape(name)}</span><div class="line">{body}{flag}</div></div>')
    return '\n'.join(output + ['</section>'])


def title_text(text):
    return unicodedata.normalize('NFKC', text).replace('、', ', ').replace('・', '·')


def main():
    expected = load_json(AUDIT / 'validation.json')
    path = DIST / 'patcher/OGG_options.bin'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected['pack_sha256']
    pack = Pack(path)
    before = load_json(ROOT / 'option_recruit_balance/census_before.json')
    old = load_json(ROOT / 'option_recruit_balance/full_review.json')['entries']
    ledger = load_json(AUDIT / 'full_review.json')
    by_uid = {entry['id']: current for entry, current in zip(old, ledger[:1000], strict=True)}
    scripts = {s['offset']: s for s in before['scripts'] if s['authored']}
    for raw_key, change in expected.get('expanded', {}).items():
        key = int(raw_key)
        script = scripts.pop(change['old_offset'])
        for current in ledger[1000:]:
            location = current['locations'][0]
            if location['chapter_key'] != key:
                continue
            uid = str(current['number'])
            by_uid[uid] = current
            script['authored'].append(dict(uid=uid, string_id=location['string_id']))
        scripts[change['new_offset']] = script
    variants = defaultdict(list)
    checked = set()
    masks = [ALL_ON, 2048, 4097, 2049, 6144, 1, 4096, 0]
    with Image(pack, ALL_ON, TARGET) as full, Image(pack, 0, TARGET) as base:
        _, master = rawmaster(full, 'SHARED.BIN')
        _, stock = rawmaster(base, 'SHARED.BIN')
        vm = machine(ram(pack, ALL_ON), master.b)
        master_start = stage_base(master)
        stock_start = stage_base(stock)
        for mask in masks:
            with Image(pack, mask, TARGET) as game:
                for keys, offset, size in loadarc(game, 14)[1]:
                    if offset not in scripts or offset in checked:
                        continue
                    script = scripts[offset]
                    key = script['keys'][0]
                    if key in CIVIL and mask != ALL_ON:
                        continue
                    checked.add(offset)
                    by_sid = {item['string_id']: by_uid[item['uid']] for item in script['authored']}
                    result = extract_blob(read(game, offset, size), key, by_sid, True)
                    found = Counter(entry['number'] for block in result for entry in block['lines'])
                    wanted = Counter(by_uid[item['uid']]['number'] for item in script['authored'])
                    assert found == wanted, (key, found - wanted, wanted - found)
                    i = key - 2000
                    title = title_text(master.text(struct.unpack_from('<H', master.b, master_start + 12 * i)[0]))
                    number = vm.cpu.run(0x2705c0, [vm.master, 2, i])
                    original = stock.b[stock_start + 12 * i + 6] if key not in REGIONAL | CIVIL else None
                    variants[key].append(dict(title=title, number=number, original=original, mask=mask, blocks=result))
    assert checked == set(scripts)
    actual = Counter(line['number'] for versions in variants.values() for v in versions for b in v['blocks'] for line in b['lines'])
    unique = expected.get('total_unique', 1000)
    placements = expected.get('total_placements', 1079)
    assert set(actual) == set(range(1, unique + 1)) and sum(actual.values()) == placements

    doc = ['<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
           f'<title>OG외전 {VERSION} 화별·장면별 전체 대사</title><style>{CSS}</style></head><body><main id="top">',
           '<h1>OG외전 수정 대사 전체본</h1>',
           f'<p class="meta">{VERSION} · 수정·추가 대사 {unique:,}종 · 스크립트 배치 {placements:,}곳 · 대사가 바뀐 36개 화</p>',
           '<p>화수는 작업 ISO에서 13개 옵션을 모두 켰을 때의 번호입니다. 본편 장은 원래 화수를 함께 표시했습니다. 옵션을 바꾸면 특히 10화 이후의 번호가 달라질 수 있습니다.</p>',
           '<p>각 장면 안에서 대사창이 나타나는 순서대로 읽을 수 있습니다. 전투 중 교전·증원과 패배는 각각 조건부 장면입니다. 수정하지 않은 본편의 대사가 두 수정 대사 사이에 들어가면 그 위치를 따로 표시했습니다.</p>',
           '<nav class="chapters" aria-label="화별 목록">']
    ordered = sorted(variants, key=lambda key: (variants[key][0]['number'], key))
    assert len(ordered) == 36
    for key in ordered:
        version = variants[key][0]
        doc.append(f'<a href="#ch-{key}">{version["number"]}화 · {escape(version["title"])}</a>')
    doc.append('</nav>')
    alternative_names = {2003: '추가 아군 옵션을 끈 경우 · 시험기와 보급',
                         2050: '추가 아군 옵션을 끈 경우 · 지원 장비만',
                         2032: '추가 아군 옵션을 끈 경우 · 국지전 연결 장면',
                         2033: '시빌워를 끈 경우 · 본편 35화의 별도 대사 흐름'}
    for key in ordered:
        version = variants[key][0]
        number = version['number']
        original = version['original']
        labels = ([f'본편 {original}화'] if original is not None else ['국지전 · 옵션 12' if key in REGIONAL else '시빌워 · 옵션 1과 12'])
        if key == 2054:
            labels.append('지상 루트')
        doc += [f'<article class="chapter" id="ch-{key}">', f'<h2>{number}화 · {escape(version["title"])}</h2>',
                '<p class="meta">' + ' · '.join(labels) + '</p>']
        doc.extend(section(block) for block in version['blocks'])
        for alternate in variants[key][1:]:
            doc.append(f'<details><summary>{escape(alternative_names[key])}</summary>')
            doc.extend(section(block) for block in alternate['blocks'])
            doc.append('</details>')
        doc.append('<a class="back" href="#top">화별 목록으로</a></article>')
    doc.append('</main></body></html>')
    result = HERE / f'OG외전_{VERSION}_화별_장면별_전체대사.html'
    text = '\n'.join(doc)
    assert len(re.findall(r'data-dialogue="\d+"', text)) == placements
    result.write_text(text, encoding='utf-8')
    print(f'{len(ordered)} chapters / {len(checked)} variants / {len(actual)} revised lines / {sum(actual.values())} placements')
    print(result)


if __name__ == '__main__':
    main()
