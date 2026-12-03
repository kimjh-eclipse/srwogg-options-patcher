"""Stage the current documentation and source after all validation succeeds."""
from pathlib import Path
import sys,json,shutil,re,hashlib
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;REPO=ROOT.parent/'srwogg-options-patcher'
VERSION='v20261204';DIST=ROOT/('release_'+VERSION)
URL='https://github.com/kimjh-eclipse/srwogg-options-patcher/releases/tag/'+VERSION
OFFICIAL='https://github.com/z3oo3z/PS2-SRWOGG-KPatch/releases/tag/SRWOGG'

def put(path,s):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(s.rstrip()+'\n',encoding='utf8')

GUIDE=f"""# 슈퍼로봇대전 OG외전 13옵션 패처 {VERSION}

[공식 선행 한글패치 v1.4.3s]({OFFICIAL})를 적용한 일본판 ISO용입니다. 선택 옵션 13개는 기본값이 모두 꺼짐입니다.

이번 수정에서는 추가 시나리오 대사 1,000종(배치 1,079곳)을 전수 검토했습니다. 211종은 내용·인물 말투를 고쳤고, 606종은 줄바꿈을 고쳤으며, 183종은 검토 후 유지했습니다. 합류·후속 대사, 국지전·시빌워의 전투 전후 인터미션과 교전 대사를 포함합니다. ZIP의 `추가대사_전수검토_스포일러.txt`에서 전체 수정 전후를 확인할 수 있습니다.

- 린은 사망자나 다른 세계의 린이 아닙니다. 본편의 마오 인더스트리 사장으로서 기체 시험·정비 지원에 참여합니다. 첫 등장과 9화 재회, 후반·종결 대사까지 같은 인물의 이야기로 정리했습니다.
- 린은 3화 종료 때, 가루인은 4화 종료 때 합류합니다. 추가 인물의 도착·합류 장면은 해당 화의 전투 종료 뒤에 이어집니다. 도착 후 치료·심문을 거쳐 나중에 출격하는 인물의 기존 일정은 유지합니다.
- 3화를 이미 지나 린이 없는 이전 세이브는 4화 종료 때 보완합니다. 4화를 이미 지나 가루인이 없는 경우는 8화 종료 때 보완합니다. 이미 보유한 인물은 다시 생성하지 않아 격추수·PP·개조를 보존합니다.
- 3화 기체·무장·강화파츠, 4화 수리·보급장치 인계도 전투 후 보급 장면으로 옮겼습니다. 지급량과 한 번만 받는 조건은 유지합니다.
- 6번은 OGs 최종 무장·기체 밸런스를 외전에 맞춰 반영합니다. 무기 번호가 같아도 다른 무기인 경우를 구분했고, 외전 고유 강화는 유지합니다. 다이젠가 통합 8무장과 원래 내장 무기 연출, 소울게인·안쥬르그·아군 슬레이드게르밀 등을 포함합니다.
- 정신기 SP 1은 포함하지 않습니다. 기존 정신기·특수능력 설명 수정과 개조비 할인, PP 2배·자금 +20%, 적 강화 등의 다른 옵션은 유지합니다.

[Windows 패처 ZIP]({URL}) · [전체 소스](https://github.com/kimjh-eclipse/srwogg-options-patcher)

## 적용

1. ZIP을 풀고 `patcher` 폴더의 EXE와 BIN을 함께 둡니다.
2. PCSX2를 종료합니다. 패처에서 ISO를 선택하고 [검사]를 누른 뒤 원하는 옵션으로 [패치 적용]을 누릅니다.
3. PCSX2를 새로 부팅하고 게임 내 메모리카드 일반 세이브를 불러옵니다. 이전 세이브 스테이트에는 예전 이벤트·실행 코드가 남습니다.
4. 1번은 새 게임부터 유지하는 구성입니다. 이번 수정만을 위해 새 게임이 필요한 것은 아니지만, 이미 지나간 합류를 모두 소급하지는 않습니다. 린 4화·가루인 8화 보완은 위에 적힌 범위에서만 작동합니다.

12번은 원본 34화 뒤 국지전 5편을 진행합니다. 1번과 12번을 함께 켜면 원본 35화 뒤 시빌워 7편이 이어집니다. 베오울프 추가 전투와 관련 리소스는 제외 상태를 유지합니다. 13번 교차 진행은 별도 옵션이며 원본 9화 종료 전에 켜고 유지합니다. 기존 추가 전투 중 세이브는 해당 분기 진입 전 일반 세이브를 이용하세요.

기준 한글판 SHA-256: `e819f1e524513bc7e273b004ba02e3977dd4fff365a5887b4eb1c8a9fc9d1e04`

## 검증

옵션 8,192개 조합, 이전 적용본 63,766개 기록 인식, 실제 게임 코드의 합류·보완 처리 60건과 통합 무장 연출 연결 24건, 주요 진행 경로를 확인했습니다. 추가 파일럿 25명의 음성 자막 3,843행(중복 제외 2,388종)과 기존 설명·정신기 데이터가 유지되는지도 대조했습니다. 처음부터 끝까지 PCSX2 실제 화면·AI·메모리카드 진행을 완료한 검증은 아닙니다.

게임 ISO·세이브·RAM 덤프는 배포하지 않습니다.
"""

def main():
    meta=json.loads((HERE/'build_metadata.json').read_text(encoding='utf8'));native=json.loads((HERE/'validation.json').read_text(encoding='utf8'));reg=json.loads((HERE/'regression_validation.json').read_text(encoding='utf8'))
    assert native['passed'] and reg['passed'] and native['pack_sha256']==reg['pack_sha256']==meta['pack_sha256']
    put(REPO/'README.md',GUIDE);put(REPO/'docs/적용안내.txt',GUIDE);put(DIST/'읽어주세요.txt',GUIDE)
    put(HERE/'release_notes.md',GUIDE+'\n\n이번 ZIP의 해시는 패키지 검증 후 아래에 기록합니다.')
    src=REPO/'src/OggOptionsPatcher.cs';text=src.read_text(encoding='utf-8-sig')
    text=re.sub(r'const string Version = "[^"]+";',f'const string Version = "{VERSION}";',text)
    put(src,text)
    patchmeta=dict(version=VERSION,file='OGG_options.bin',sha256=meta['pack_sha256'],bytes=meta['pack_size'],options=13,profiles=8192,format_version=2)
    put(REPO/'patch-data.json',json.dumps(patchmeta,ensure_ascii=False,indent=2))
    changes=REPO/'CHANGELOG.md';old=changes.read_text(encoding='utf-8-sig')
    note='''## v20261204

추가 시나리오 대사 1,000종 전수 검토: 211종의 내용·말투, 606종의 줄바꿈 교정. 본편 린의 사망·평행세계 설정을 제거하고 린3화·가루인4화 전투 후 합류로 수정했습니다. 3화·4화 보급도 전투 후로 옮겼습니다. 린4화·가루인8화 누락 보완은 보유 인물을 재생성하지 않습니다. OGs 최종 공통 무장·기체 밸런스, 다이젠가8무장과 정확한 내장 무기 연출 연결을 반영했습니다. 시빌워 의존 조건과 베오울프 제외, 다른13옵션은 유지합니다.
'''
    if '## v20261204' not in old:put(changes,old.replace('# 변경 이력','# 변경 이력\n\n'+note,1))
    # Authoring sources and own-dialogue ledger only. No game or RAM payloads.
    dest=REPO/'tools/work_ogg/option_recruit_balance';dest.mkdir(parents=True,exist_ok=True)
    for name in ['logo.py','layout.py','review_edits.py','prepare.py','balance.py','build.py','census.py','report.py','validate.py','validate_regression.py','census_before.json','full_review.json','build_metadata.json','validation.json','regression_validation.json','selftest.json']:
        shutil.copy2(HERE/name,dest/name)
    for name in ['ogs_profile_readonly.py','probe_recruit_actor.py']:shutil.copy2(ROOT/name,REPO/'tools/work_ogg'/name)
    put(dest/'README.md','''# 2026-12-04 대사·합류·밸런스 수정

기준 배포는 v20261129.1입니다. `census_before.json`의1,000종 전체를 읽고 검토했으며 `full_review.json`에 유지한 대사까지 모두 기록했습니다. `review_edits.py`와 `prepare.py`가 실제 교정과 합류 시점 변경을 정의합니다. `layout.py`는 전각26칸/3줄/128바이트 제한을 검사합니다.

`build.py`는 원본 ISO와 이전 배포 BIN·OGs 최종 참조판이 있는 작업 환경에서 새 BIN을 만듭니다. ISO를 수정하는 스크립트가 아닙니다. `validate.py`는 별도의 실제 전투 RAM을 사용하는 오프라인 명령 검증입니다. 게임 원본·참조판·RAM은 포함하지 않습니다. 배포 패처 자체의 컴파일은 저장소 루트 `build.ps1`과 릴리즈 ZIP의 BIN으로 가능합니다.

이번 검토 범위: 모든 추가 LOGO 대사(합류·후속·국지전·시빌워·전후 인터미션·교전 대사), 옵션별 복제본, 일반 세이브의 앞선 합류 플래그, 기존 번역 음성 자막·설명 데이터 보존. 렌더링/AI/카드I/O를 포함한 전체 플레이 완료 주장은 하지 않습니다.
''')
    plan=json.loads((ROOT/'story_plan_25_v1.json').read_text(encoding='utf8'));plan['version']='2.0';plan['date']='2026-12-04'
    plan['title']='OG외전 추가 아군25편성 — 현행 합류·후속 시나리오'
    plan['status']='v20261204 데이터·네이티브 명령 검증 완료. 전체 실제 플레이 검증은 별도.'
    plan['premise']='24명의 표류자와 본편의 린 마오가 동행한다. 표류자 설정은 창작이며, 린은 사망하거나 차원이동한 인물이 아니다.'
    plan['rules'][0]='추가25편성 가운데24편성은 평행세계에서 넘어온 생존자다. 린은 이 세계의 마오 인더스트리 사장 본인이다.'
    plan['rules'][1]='원작 생존 인물을 다루는 평행세계 설정은 원작에 없는 창작 분기임을 구분한다. 본편에서 사망한 것으로 설명하지 않는다. 린에는 이 설정을 적용하지 않는다.'
    plan['rules'][2]='린을 두 사람으로 나누지 않는다. 다른 표류자의 세계에는 이쪽 세계와 다른 사건이 있었으며, 원작 생존을 취소하는 설명으로 쓰지 않는다.'
    plan['rules'][7]='도착·합류 장면은 전투 종료 뒤에 배치한다. 린3화·가루인4화 합류. 다른 인물의 치료·심문에 따른 출격 대기 일정은 유지한다.'
    plan['rules'][11]='기체·파일럿의 초기 개조와15·19화 무장 해금 일정을 따른다. OGs 공통 밸런스는6번 선택에 따라 적용한다.'
    for person in plan['characters']:
        if person['name']=='린':
            person.update(arrival=3,playable=3,episode_title='현장으로 돌아온 사장',departure='차원이동 없음. 본편의 린 마오가 시험·정비 지원을 위해 방문한다.',
                          entrance='3화 종료 뒤 기체 시험 자료를 확인하러 온 린이 착륙한다.',
                          relationship='현지 린과 표류한 린을 구분하는 설정을 없앤다. 이름과는 원래의 관계로 재회한다.',
                          choice='마오 인더스트리의 기술 지원과 직접 기체 운용으로 일행을 돕는다.',
                          robot_story='기존 휴케바인을 직접 운용한다. 블랙홀 캐논은 안전 점검·조정 후15화 종료에 해제한다.',
                          followup='9화 이름과 재회. 종전 후에는 회사의 기술력으로 다른 표류자들의 귀환 연구를 지원한다.',
                          dialogue=['린: 시험 자료를 받았어. 기술진만 보내기보다는 내가 직접 보는 게 낫겠더군.','카이: 좋다. 함께 가자. 다만 사장이라고 무리하는 걸 봐주지는 않겠다.'])
        if person['name']=='가루인':
            person['playable']=4
            person['choice']='4화 전투 종료 후 통제 신호를 끊고 생명 유지 상태를 안정시킨 뒤 동행한다.8화에는 젠가·레첼과 다시 만난다.'
    put(ROOT/'story_plan_25_current.json',json.dumps(plan,ensure_ascii=False,indent=2));shutil.copy2(ROOT/'story_plan_25_current.json',REPO/'docs/story-plan-current.json')
    print('Staged release guide, full reviewed source and current story plan.')

if __name__=='__main__':main()
