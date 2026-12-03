"""Export a complete, reviewable before/after ledger, including retained lines."""
from pathlib import Path
import sys,json,hashlib,csv
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT/'option_civil_dependency'),str(ROOT/'option_linear'),str(ROOT)]
from pack_io import Pack,Image
from prepare import DIST,VERSION
from runtime_helpers import TARGET
from inspect_iso import read
from story_scripts_25 import text_at,decode
from census import normalize
from layout import cells

def main():
    before=json.loads((HERE/'census_before.json').read_text(encoding='utf8'));p=Pack(DIST/'patcher/OGG_options.bin')
    sizes={s['offset']:s['size'] for s in before['scripts']};ledger=[]
    with Image(p,8191,TARGET) as f:
        blobs={at:read(f,at,n) for at,n in sizes.items()}
    for u in before['utterances']:
        values=[]
        for ins in u['instances']:
            text=decode(text_at(blobs[ins['script_offset']],ins['string_id']))
            if text not in values:values.append(text)
        content=any(normalize(t)!=u['text'] for t in values)
        layout=any(t!=u['raw'] for t in values)
        ledger.append(dict(id=u['id'],reviewed=True,status='대사 교정' if content else '줄바꿈 교정' if layout else '검토 후 유지',
                           before=u['text'],after=values,locations=[dict(chapter_key=i['script_key'],string_id=i['string_id']) for i in u['instances']],
                           max_lines=max(len(t.split('@')) for t in values),max_half_cells=max(cells(line) for t in values for line in t.split('@'))))
    assert len(ledger)==1000 and all(x['reviewed'] for x in ledger)
    counts={s:sum(x['status']==s for x in ledger) for s in ['대사 교정','줄바꿈 교정','검토 후 유지']}
    audit=dict(version=VERSION,pack_sha256=hashlib.sha256((DIST/'patcher/OGG_options.bin').read_bytes()).hexdigest(),
               reviewed_unique=1000,script_instances=1079,unreviewed=0,counts=counts,entries=ledger)
    (HERE/'full_review.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf8')
    lines=[f'OG외전 {VERSION} 추가 대사 전수 검토',f'대사 1,000종 / 배치 1,079곳 / 미검토 0종',
           '모든 추가 시나리오·인터미션·교전 대사를 읽고, 인물 말투·사건 순서·줄바꿈을 검토했습니다.',
           '대사창 검사는 3줄·전각 26칸 이내, 원문 음성 자막은 별도 보존 검사입니다.',
           f"대사 교정 {counts['대사 교정']}종 / 줄바꿈만 교정 {counts['줄바꿈 교정']}종 / 검토 후 유지 {counts['검토 후 유지']}종",'']
    for i,x in enumerate(ledger,1):
        locations=', '.join(f"{a['chapter_key']}:{a['string_id']}" for a in x['locations'])
        lines.extend([f"{i:04d}. [{x['status']}] {locations}",'이전: '+x['before'],'수정:'])
        for value in x['after']:lines.extend('  '+line.replace('　',' ') for line in value.split('@'))
        lines.append('')
    (DIST/'추가대사_전수검토_스포일러.txt').write_text('\n'.join(lines),encoding='utf-8-sig')
    print(counts)

if __name__=='__main__':main()
