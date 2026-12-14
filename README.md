<div align="center">

# Engineering Visual Lesson

**공학 교재·강의 노트·논문의 생략된 추론을<br>글 · 그림 · 동적 수식이 연결된 단일 오프라인 HTML 수업으로 만드는 에이전트 스킬**

[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Offline Single HTML](https://img.shields.io/badge/Output-Offline%20Single%20HTML-0F766E?style=flat-square)](SKILL.md)
[![KaTeX Embedded](https://img.shields.io/badge/Math-KaTeX%20Offline-1E40AF?style=flat-square)](references/formulas.md)
[![Manim 0.22.1](https://img.shields.io/badge/Derivation-Manim%200.22.1-6D28D9?style=flat-square)](references/manim.md)
[![Playwright Verified](https://img.shields.io/badge/Browser-5--Width%20Verified-15803D?style=flat-square)](scripts/check-browser.cjs)
[![Domains](https://img.shields.io/badge/Examples-10%2B%20Engineering%20Topics-B45309?style=flat-square)](#동봉-예제-한눈에-보기)

[핵심 특징](#핵심-특징) · [미리보기](#미리보기) · [에이전트 설치](#에이전트에서-사용하기) · [빠른 시작](#빠른-시작) · [동봉 예제](#동봉-예제-한눈에-보기) · [검증](#검증과-품질-기준) · [문서 안내](#작성-가이드)

<br>

<img src="docs/images/preview-kirk.png" alt="글, 그림, 수식과 연속 슬라이더가 한 화면에 연결된 최적제어 수업 미리보기" width="880">

<sub>문장의 굵은 이름, 그림의 물리량, 수식의 항을 같은 이름으로 연결하고 연속 슬라이더·직접 드래그로 확인할 수 있습니다.</sub>

</div>

---

## 왜 만들었나요?

공학 교재와 강의 필기는 익숙한 독자를 기준으로 중간 추론, 고정 조건, 기호의 방향과 단위를 자주 생략합니다. 반대로 일반적인 인터랙티브 웹 자료는 조작을 강제하거나 외부 CDN·프레임워크에 의존해 오프라인에서 열리지 않는 경우가 많습니다.

**Engineering Visual Lesson**은 에이전트가 다음 원칙을 지켜 한국어 공학 수업을 설계·제작·검산하도록 안내하는 독립 실행형 스킬입니다.

## 핵심 특징

| 원칙 | 설명 |
|---|---|
| **스크롤만으로 완결되는 초독 흐름** | 조작이나 펼침 없이 위에서 아래로 읽는 것만으로 핵심 질문, 근거, 반례, 적용 범위가 이어집니다. |
| **글 · 그림 · 수식의 일체화** | 본문의 한국어 이름, 그림의 해당 부분, 수식의 항을 같은 이름과 색으로 묶습니다. 마우스·터치·키보드로 어느 쪽을 짚어도 함께 강조됩니다. |
| **연속 · 직접 조작** | 중간값과 경계가 중요한 물리량은 버튼 대신 슬라이더와 물체 직접 드래그, 부드러운 왕복 재생으로 확인합니다. |
| **동적 수식 전개 (Manim)** | 자리 이동·대입·상쇄가 중요한 식은 Manim 벡터 경로로 변환해 중간 정지·되감기·전후 비교를 지원합니다. |
| **전이 문제와 출고 검증** | 처음 예제를 그대로 베껴 풀 수 없는 변형 문제와 오답별 복습 연결을 구성하고, `--audit`과 오프라인 브라우저 검사로 출고 전 결함을 걸러냅니다. |
| **전범위 적응형 사전 진단 (v3)** | 수업 제작 전 5계층·멀티트랙 베이지안 그래프(정확 Junction-Tree + EER)와 필수/보조 간선 분리, 단답형 소계산·확신도·자유 메모로 모든 트랙을 직접 점검하고 막힌 가지를 최하위 기초까지 이진탐색합니다. |
| **단일 오프라인 HTML** | Python 3.9+ 표준 라이브러리와 동봉 자산만으로 KaTeX 폰트까지 내장된 단일 HTML 파일을 생성합니다. 외부 네트워크 요청은 0건입니다. |

---

## 미리보기

<table>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-lever.png" alt="정역학 막대 균형 연속 조절 수업" width="100%">
      <br>
      <sub><b>정역학 · 연속 조절과 직접 드래그</b> (<code>lever-example.py</code>)<br>추를 직접 옮기거나 슬라이더를 움직이며 좌우 모멘트와 합모멘트 식을 함께 비교합니다.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-coupled.png" alt="열전달 두 겹 벽 첫 화면" width="100%">
      <br>
      <sub><b>열전달 · 첫 질문과 두 겹 벽 모형</b> (<code>coupled.json</code>)<br>열전도율이 다른 두 층의 온도 분포와 경계 온도 식 전개를 한 흐름으로 읽습니다.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <img src="docs/images/preview-diagnostic.png" alt="전범위 적응형 사전 진단 v3 모드 선택, 트랙 현황, 단답형 소계산, 자유 메모 화면" width="100%">
      <br>
      <sub><b>전범위 적응형 진단 v3 · 표준/정밀 모드·트랙 점검·자유 메모</b> (<code>diagnostic.py</code>)<br>5개 트랙 커버리지 현황, 단답 소계산, <code>헷갈림</code> 토글, “어디서 막혔는지” 직접 메모를 지원합니다.</sub>
    </td>
    <td width="50%" align="center">
      <img src="docs/images/preview-diagnostic-result.png" alt="24노드 5계층 지식 경계 지도와 맞춤 커리큘럼 설계안" width="100%">
      <br>
      <sub><b>24노드 전범위 지식 지도 &amp; 클릭 직접 검증</b> (<code>learner-profile.json</code> v3)<br>정확 Junction-Tree 추론 결과에서 <code>직접</code>/<code>추론</code>을 구분하고, 추론 점선 카드를 클릭해 즉시 검증합니다.</sub>
    </td>
  </tr>
</table>

---

## 에이전트에서 사용하기

이 저장소의 루트가 곧 스킬 폴더입니다. 사용 중인 코딩 에이전트의 스킬 디렉터리에 `engineering-visual-lesson` 이름으로 복제하세요.

```sh
# Codex / 일반 에이전트 스킬 경로 예시
git clone https://github.com/Radon213/engineering-visual-lesson.git ~/.codex/skills/engineering-visual-lesson

# 또는 프로젝트 내부 .agents/skills 경로 예시
git clone https://github.com/Radon213/engineering-visual-lesson.git .agents/skills/engineering-visual-lesson
```

직접 경로를 지정할 때는 에이전트가 [SKILL.md](SKILL.md)를 읽도록 안내하면 됩니다.

### 프롬프트 예시

> `$engineering-visual-lesson` 첨부한 회로이론 노트로, 같은 1초 동안 축전기에 쌓이는 전하가 왜 점점 줄어드는지 처음 배우는 학생이 스크롤만으로 이해할 수 있게 원고와 오프라인 HTML을 만들어 줘. 저항을 바꿨을 때 스스로 판단하는 전이 문제도 넣어 줘.

> `$engineering-visual-lesson` 정역학에서 힘의 크기가 달라도 회전축으로부터의 거리에 따라 균형을 이룰 수 있는 이유를 설명해 줘. 추를 손으로 끌거나 슬라이더로 움직이면서 모멘트 식의 각 항이 어떻게 바뀌는지 확인할 수 있게 만들어 줘.

---

## 빠른 시작

일반 HTML 빌드는 **Python 3.9 이상 표준 라이브러리**와 저장소에 포함된 파일만 사용합니다. 별도 패키지 설치가 필요 없습니다.

```sh
# 1. 초고/형식 검사
python3 scripts/render.py references/charging.json --check

# 2. 수치·검산 확인
python3 scripts/render.py references/charging.json --proof

# 3. 새 완성 v2 원고 출고 검사 (형식 · 연습 · 초독 · 시각 · 연결 일괄)
python3 scripts/render.py references/charging.json --audit

# 4. 단일 오프라인 HTML 생성
python3 scripts/render.py references/charging.json lesson.html
```

생성된 `lesson.html`은 인터넷 연결 없이 브라우저에서 바로 열 수 있습니다.

### 예제 생성기 실행

연속 조절이나 시각 실험이 포함된 원고는 Python 생성기로 바로 만들어 수정할 수 있습니다.

```sh
python3 references/lever-example.py lever.json
python3 scripts/render.py lever.json --audit
python3 scripts/render.py lever.json lever.html
```

새 수식 전개 벡터를 직접 다시 렌더링할 때만 Manim(`0.22.1`)과 TeX 환경에서 `--manim` 옵션을 사용합니다. 자세한 절차는 [Manim 제작 절차](references/manim.md)를 참고하세요.

---

## 동봉 예제 한눈에 보기

최적제어 외 다양한 공학 과목에서 바로 참고하고 재현할 수 있도록 **완성 v2 원고 10편**과 **예제 생성기 3종**을 함께 제공합니다.

| 분야 | 파일 | 다루는 핵심 개념과 표현 방식 |
|---|---|---|
| **정역학** | [lever-example.py](references/lever-example.py) | 회전축 거리와 모멘트 균형 · 연속 슬라이더 + 직접 드래그 + 문장·그림·식 연결 |
| **전기회로** | [charging.json](references/charging.json) | RC 회로 충전 전류 감소 · 항별 해설 + Manim 3단계 식 전개 |
| **열전달 (단일층)** | [wall.json](references/wall.json) | 평판 두께와 열전달률 · 고정 조건(온도 차 vs 전력) 구분 |
| **열전달 (이중층)** | [coupled.json](references/coupled.json) · [connected-example.py](references/connected-example.py) | 두 겹 벽의 경계 온도 · 조건 공유 연결 문단 + Manim 2단계 전개 |
| **유체역학** | [flow.json](references/flow.json) | 관 단면적과 평균 유속 · 연속 방정식과 유량 보존 |
| **계측 · 센서** | [sensor.json](references/sensor.json) | 불균일 시각 표본의 부호·단위 · 미관측 구간 보간 금지와 정밀 눈금 |
| **신호 · 파동** | [experiment-example.py](references/experiment-example.py) | 두 파형의 위상 차와 합성 · 시각 실험과 대표 상태 추적 |
| **수치해석** | [difference.json](references/difference.json) · [prose-example.json](references/prose-example.json) | 중심/전진 차분 오차, 시간 적분 · 그림 없이 초독 흐름만으로 구성한 사례 포함 |
| **측량 · 재료** | [grade.json](references/grade.json) | 수평 거리 vs 경사 거리 · 분모 정의에 따른 기울기 비교 |
| **컴퓨터공학 · OS** | [pages.json](references/pages.json) | 페이지 교체 절차(FIFO vs LRU) · 수식 없는 실행표·중간 상태 비교 |
| **통계 · 품질공학** | [quality.json](references/quality.json) | 불량 검사 조건부 비율(19/20 vs 19/68) · 분모 구분과 모바일 유지 교차표 |

> 이전 v1 형식의 호환 예제는 [rc-example.json](references/rc-example.json)과 [기존 v1 안내](references/legacy.md)에 보존되어 있습니다.

---

## 검증과 품질 기준

### 1. 저장소 자체 회귀 검사

```sh
python3 scripts/selftest.py
```

- 출고 실패 시험 26건(작은 값 부호 오류, 정의역 위반, 누락된 오답 근거, 덮어쓰기 방지 등)
- 적응형 진단 v3 검사 10건(순환 DAG, 계층 역전, 객관식 1.8배 길이 편향, 잘못된 단답 수치, 필수/보조 간선 중복, 미선언 트랙, 전 트랙 커버리지, `헷갈림+정답` 승격 차단, 고확신 오개념·자유 메모·2차 드릴 플래그)
- 연결 원고 손상 사례 30건, 전개·표기 오류 거절 31건, 잘못된 원고 107건 거부
- 빌드된 HTML에서 저자 검산 기록(`review`, `verify`)이 학생용 출력에 노출되지 않는지 검사

### 2. 오프라인 브라우저 검사 (선택)

Node.js, Playwright, Chrome 또는 Chromium이 설치된 환경에서 생성한 HTML을 5개 화면 폭(`320`, `390`, `768`, `1280`, `1440px`)으로 검사합니다.

```sh
node scripts/check-browser.cjs lesson.html
```

- 외부 네트워크 요청 0건, KaTeX 렌더링 오류 0건, 가로 넘침·잘림 여부
- 슬라이더·직접 드래그·터치 가림 방지, 오답 선택·해설·다시 풀기·복습 연결
- Manim 전개 단계 및 프레임 일관성

> [!NOTE]
> 자동 검사는 형식·수치 허용차·눈금·레이아웃·조작 안정성을 확인합니다. 수식의 물리적 가정과 출처의 타당성은 [교정·검증 절차](references/evaluation.md)에 따라 원자료와 직접 대조하며, 자동 통과가 실제 학생의 시험 성적 향상을 보장하지는 않습니다.

---

## 저장소 구조

```text
engineering-visual-lesson/
├── SKILL.md                 # 에이전트 진입점 (작업 분기 · 핵심 원칙 · 실행 명령)
├── agents/openai.yaml       # 에이전트 메타데이터 및 기본 프롬프트
├── assets/                  # 오프라인 HTML 뷰어 자산 (KaTeX 폰트 내장)
├── references/              # 작성 지침(.md) · 동봉 예제(.json) · 생성기(*-example.py)
├── scripts/                 # render.py · selftest.py · check-browser.cjs · manim 도구
└── docs/images/             # README 미리보기 스크린샷
```

## 작성 가이드

- [SKILL.md](SKILL.md) — 요청 유형별 작업 범위, 설계 순서, 기본 명령
- [원고 규격과 실행 예제](references/manuscript.md) — JSON v2 구조, 표본과 검산, 저자 검산 기록
- [과목에 맞는 설명과 반례](references/teaching.md) — 공학 분야별 첫 비교와 흔한 오해
- [한국어 설명과 교정](references/writing.md) — 초독 흐름, 기호 병기, 용어 풀이
- [문장·그림·수식 연결](references/connections.md) — 같은 이름과 기준의 연결 문단 설계
- [연속 조절과 직접 조작](references/continuous.md) — 슬라이더, 물체 드래그, 왕복 재생 기준
- [그림 설계](references/experiments.md) · [원리 그림](references/model.md) — 시각 실험과 좌표 모형 선택
- [항별 설명과 대입](references/formulas.md) · [부분식 전개](references/transform.md) · [Manim 제작 절차](references/manim.md)
- [적응형 선수지식 진단](references/diagnostic.md) · [진단 예제](references/diagnostic.example.json)
- [교정·검증 절차](references/evaluation.md) · [실제 반례와 선택지](references/review.md) · [기존 v1](references/legacy.md)
