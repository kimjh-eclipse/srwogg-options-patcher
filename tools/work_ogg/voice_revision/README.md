# 추가 대사와 밸런스 작성 도구

번호별 TXT는 `option_recruit_balance/full_review.json`의 대사 순서와 대응합니다. 이 폴더의 작성 도구는 로컬 분석 환경과 선행 BIN을 사용합니다. 일반 Windows 패처를 빌드하려면 저장소 루트의 `build.ps1`에 배포 ZIP의 BIN을 지정하세요.

`build_voice.py --scene-fixes`는 8~9화 재회 대사를 갱신합니다. `build_civil_intermission.py`는 시빌워 전후 대사, `build_seolla_rivale.py`는 제오라와 리바레를 수정합니다. `export_scenes.py --civil-intermissions`로 화별 대사본을 생성합니다.
