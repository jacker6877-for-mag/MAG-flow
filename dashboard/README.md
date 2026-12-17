# 에이전트 모니터링 대시보드

게시판(`98-Bus`)·결과(`99-Agent`)·git·세션 기록을 읽어 보여 주는 **읽기 전용** 웹 화면이다. 설치할 것은 없다(Python 표준 라이브러리 + 이미 있는 PyYAML).
설계: `docs/superpowers/specs/2026-12-17-dashboard-design.md`

## 처음 한 번
```powershell
python dashboard/server.py --setup
```
사용자 이름과 비밀번호(12자 이상)를 묻고 `dashboard/config.local.json`에 해시로 저장한다. `cert.pem`·`key.pem`(자체 서명, 10년)이 없으면 만든다. 이 세 파일과 `access.log`는 git에 들어가지 않는다.

## 실행
```powershell
python dashboard/server.py
```
- 같은 PC: `https://localhost:8443`
- 밖에서: `https://jacker1418.iptime.org:8443` — 공유기에서 **외부 8443/TCP → 이 PC 8443/TCP** 포트포워딩, 윈도우 방화벽에서 8443 인바운드 허용이 필요하다.
- 자체 서명 인증서라 처음 접속할 때 브라우저 경고가 한 번 나온다("고급 → 계속").
- 탐색기에서는 `dashboard\start.cmd`를 실행해도 된다.

PC를 켤 때 자동으로 띄우려면 작업 스케줄러에 등록한다(직접 실행, 관리자 권한 불필요):
```powershell
schtasks /Create /TN "HW Agent Dashboard" /SC ONLOGON /TR "\"<저장소 경로>\dashboard\start.cmd\""
```

## 설정 (`config.local.json`)
| 키 | 기본값 | 뜻 |
|---|---|---|
| `port` | 8443 | 여는 포트 |
| `root` | 주 체크아웃 | `projects/`가 있는 폴더 |
| `ref` | `origin/master` | 에이전트 정의·`shared/bus/*.yaml`·`docs/HANDOFF.md`를 읽는 git 기준. `git fetch`를 해야 최신이 된다 |
| `user`, `password` | — | `--setup`이 쓴다 (비밀번호는 PBKDF2 해시) |

## 보안
- 로그인 전에는 로그인 화면과 CSS만 준다. 세션 12시간, 같은 IP에서 5회 틀리면 15분 잠금. 동시 연결은 64개(같은 IP 8개), 연결 하나는 30초 안에 끝나야 한다. 기록은 `dashboard/access.log`(1MB에서 `.1`로 돌림).
- 자체 서명 인증서는 브라우저가 진짜인지 확인해 주지 않는다. 경고를 그냥 넘기는 습관이면 공용 와이파이 같은 곳에서 가짜 서버에 비밀번호를 넘길 수 있다. `dashboard/cert.pem`을 쓰는 기기(휴대폰·노트북)에 신뢰하는 인증서로 설치해 두면 경고가 사라지고, 그 뒤에 뜨는 경고는 진짜 이상 신호가 된다.
- 읽기 전용이다. 승인 답·에이전트 실행·파일 내려받기는 없다.
- 비밀번호를 잊었으면 `--setup`을 다시 한다. 서버를 다시 켜면 모든 세션이 끊긴다.

## 시험
```powershell
python -m unittest dashboard.test_dashboard
```
`python dashboard/server.py --no-tls`는 127.0.0.1에만 HTTP로 여는 개발용이다.

## 한계
- 요금제 한도(5시간·주간 %)는 보여 주지 않는다. 사용량은 게시판 실행 비용과 이 저장소 세션의 토큰 합계다.
- git 흐름과 개발 이력은 서버를 띄운 체크아웃이 아는 범위(마지막 `git fetch`)까지다.
- 에이전트 "개발 중/실사용"은 정의 파일과 완료된 요청으로 자동 판정한다. 전체 탭의 표에서 에이전트를 누르면 아래에 작업 목록(최신순)과 작업 상세(작업명·나의 피드백·에이전트 작업 내용)가 나온다. "나의 피드백"은 게시판 사건 기록에서 사용자가 남긴 답·수정 요청이다(재시도에 붙은 글은 직전 실패 보고라 뺀다). git은 따로 git 탭에 있다. 작업 상세 맨 위의 "최종 결과물" 카드는 마지막 실행 결과에 적힌 산출물이고, 그림·HTML·PDF·글 파일(yaml·json·md·csv 등, 20MB 이하)은 누르면 바로 열린다(`/api/artifact`). 결과 JSON에 적힌 경로 중 프로젝트 폴더 안의 파일만 열고, 스크립트가 돌지 않게 CSP sandbox를 붙여 보낸다. STEP·DXF·zip·KiCad 파일은 이름만 보인다.
- 에이전트별 토큰은 게시판 요청의 `session_id`로 세션 기록을 찾아 더한다. 기록이 이 PC에 남아 있는 요청만 잡히고, Codex 요청과 게시판을 거치지 않은 대화 세션은 "직접 작업"으로 묶인다.
- 커밋 상세의 "작업 결과 요약"은 커밋 제목·설명과 폴더별 바뀐 파일·줄 수다. `docs/HANDOFF.md` 변경은 뺀다.
