"""Create the ZIP-only release after successful canonical application."""
from pathlib import Path
import sys,json,hashlib,shutil,zipfile
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;REPO=ROOT.parent/'srwogg-options-patcher'
VERSION='v20261204';DIST=ROOT/('release_'+VERSION)

def load(name):return json.loads((HERE/name).read_text(encoding='utf-8-sig'))
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(path,text):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text.rstrip()+'\n',encoding='utf8')

def main():
    meta=load('build_metadata.json');canonical=load('canonical_verification.json');native=load('validation.json');regression=load('regression_validation.json');review=load('full_review.json')
    assert canonical['passed'] and canonical['mask']==8191
    assert meta['pack_sha256']==native['pack_sha256']==regression['pack_sha256']==review['pack_sha256']==sha(DIST/'patcher/OGG_options.bin')
    assert native['passed'] and regression['passed'] and native['native_reinforcement']['actual_native_CA_checks']==60
    assert review['unreviewed']==0 and review['reviewed_unique']==1000
    assert load('selftest.json')==dict(passed=True,profiles=8192,checkboxes=13)
    # The public source build, rather than a stale local executable, ships.
    assert json.loads((HERE/'source_build_check/selftest.json').read_text(encoding='utf-8-sig'))==load('selftest.json')
    shutil.copy2(HERE/'source_build_check/OGG_Options_Patcher.exe',DIST/'patcher/OGG_Options_Patcher.exe')
    assert meta['pack_sha256'].encode('utf-16le') in (DIST/'patcher/OGG_Options_Patcher.exe').read_bytes()
    src=DIST/'source';(src/'src').mkdir(parents=True,exist_ok=True)
    for path in ['src/OggOptionsPatcher.cs','build.ps1','patch-data.json']:shutil.copy2(REPO/path,src/path)
    put(src/'README.md','''# 패처 소스 빌드

ZIP을 푼 위치에서 PowerShell로 다음 명령을 실행합니다.

    .\source\build.ps1 -PackPath .\patcher\OGG_options.bin

Windows .NET Framework C# compiler로 EXE를 만들고8,192개 옵션 조합을 검증합니다. BIN은 이 버전의 릴리즈 파일을 사용합니다. 게임 ISO·세이브·RAM은 포함하지 않습니다.

전체 대사 교정·합류·밸런스 작성 코드와 검토 기록:
https://github.com/kimjh-eclipse/srwogg-options-patcher/tree/v20261204/tools/work_ogg/option_recruit_balance
''')
    proof=dict(passed=True,version=VERSION,pack_sha256=meta['pack_sha256'],canonical=canonical,
               dialogue_review={k:review[k] for k in ['reviewed_unique','script_instances','unreviewed','counts']},
               native_validation=native,regression=regression,selftest=load('selftest.json'),
               previous_profiles=meta['legacy_profiles'],extra_full_ISOs_created=0,live_playthrough=False)
    put(DIST/'검증결과.json',json.dumps(proof,ensure_ascii=False,indent=2))
    put(DIST/'수정내역.txt','''v20261204

추가 시나리오 대사1,000종 전수 검토: 내용·말투211종, 줄바꿈606종 교정 /183종 검토 후 유지.
린은 본편의 살아 있는 린 마오로 정리.3화 종료 합류, 가루인은4화 종료 합류.
기존 세이브의 린4화·가루인8화 누락 보완. 보유 인물은 재생성하지 않음.
추가 인물 도착·합류 및3·4화 보급 대사를 전투 후에 배치.
OGs 최종 공통 무장·기체 밸런스와 다이젠가8무장·정확한 내장 무기 연출 연결 반영.
SP1 제외 유지. 설명·음성·기존13옵션과 시빌워 의존 조건 유지. 베오울프전 제외 유지.

상세 적용법은 읽어주세요.txt, 모든 수정 전후는 추가대사_전수검토_스포일러.txt 참조.
''')
    files=[Path(x) for x in ['patcher/OGG_Options_Patcher.exe','patcher/OGG_options.bin','읽어주세요.txt','수정내역.txt','추가대사_전수검토_스포일러.txt','검증결과.json','source/src/OggOptionsPatcher.cs','source/build.ps1','source/patch-data.json','source/README.md']]
    put(DIST/'SHA256SUMS.txt','\n'.join(sha(DIST/x)+'  '+x.as_posix() for x in files));files.append(Path('SHA256SUMS.txt'))
    output=DIST/f'SRWOGG_Options_kr_{VERSION}.zip'
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for x in files:z.write(DIST/x,x.as_posix())
    with zipfile.ZipFile(output) as z:
        assert z.testzip() is None and z.namelist()==[x.as_posix() for x in files]
        assert not any(Path(x).suffix.lower() in ['.iso','.p2s','.ram','.ps2'] for x in z.namelist())
        for x in files:assert hashlib.sha256(z.read(x.as_posix())).hexdigest()==sha(DIST/x)
    result=dict(version=VERSION,pack_sha256=meta['pack_sha256'],zip=str(output.resolve()),zip_sha256=sha(output),zip_bytes=output.stat().st_size,zip_members=len(files),canonical_sha256=canonical['sha256'])
    put(HERE/'package_metadata.json',json.dumps(result,ensure_ascii=False,indent=2))
    m=json.loads((REPO/'patch-data.json').read_text(encoding='utf8'));m['release_zip_sha256']=result['zip_sha256'];put(REPO/'patch-data.json',json.dumps(m,ensure_ascii=False,indent=2))
    notes=(HERE/'release_notes.md').read_text(encoding='utf8').replace('이번 ZIP의 해시는 패키지 검증 후 아래에 기록합니다.',f"ZIP SHA-256: `{result['zip_sha256']}`")
    put(HERE/'release_notes.md',notes)
    # Preserve a compact, reproducible local application audit.
    journal=dict(applied=True,target=str((ROOT.parent/'SRWOGS_EX_K_TEST.ISO').resolve()),before_sha256='456439fef3ae55ed9833d8443b4e9b1ab2ce0e64ca680d38bd7064266ee221cb',
                 after_sha256=canonical['sha256'],pack_sha256=meta['pack_sha256'],mask=8191,backup=str((ROOT.parent/'SRWOGS_EX_K_TEST.ISO.v20261204.oggbak').resolve()),
                 extra_full_ISOs_created=0,original_ISO_written=False,intermediate_build_restored=load('intermediate_restored.json'))
    put(HERE/'application_journal.json',json.dumps(journal,ensure_ascii=False,indent=2))
    statefile=ROOT/'current_target.json';state=json.loads(statefile.read_text(encoding='utf8'))
    assert state['current_sha256']==journal['before_sha256'] or state['current_sha256']==canonical['sha256']
    state.update(current_sha256=canonical['sha256'],last_edit_journal=str((HERE/'application_journal.json').resolve()),
                 prepared_patch_release=VERSION,prepared_pack_sha256=meta['pack_sha256'],rin_join_chapter=3,garuin_join_chapter=4,
                 rin_identity='본편의 살아 있는 린 마오; 평행세계·사망 설정 없음',additional_arrival_and_join_dialogue_after_battle=True,
                 full_dialogue_review=dict(unique=1000,instances=1079,content_revisions=211,linebreak_only=606,retained=183,unreviewed=0),
                 excluded_beowulf_stage=True)
    put(statefile,json.dumps(state,ensure_ascii=False,indent=2))
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
