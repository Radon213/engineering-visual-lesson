# 적응형 선수지식 진단 (Adaptive Prerequisite Diagnostic)

학습자의 사전 지식이나 중간고사 기억이 불명확한 상태에서 여러 강 분량의 수업을 바로 만들면, **이미 아는 기초를 장황하게 설명(전문성 역전 효과)**하거나 반대로 **실제로 막히는 선수 개념을 1~2문장으로 건너뛰는** 문제가 생긴다.

이 절차는 **Knowledge Space Theory (KST)**의 선수 그래프(DAG)와 **BLIM 3가지 응답 갱신**(정답 · 오답 · 모름), **Half-Split + 즉각 하향 드릴**을 결합해 **10~12문항(3~4분)** 안에 학습자의 정확한 지식 경계(**Knowledge Frontier**)를 찾아낸다.

> 사용자가 *"진단 없이 바로 만들어 줘"* 또는 *"1~3장은 아예 모르니 기초부터 다 쪼개 줘"*처럼 수준을 이미 명확히 지정했다면 이 단계를 강요하지 않고 바로 제작으로 들어간다.

## 1. 선수 지식 그래프(`diagnostic.json`) 설계 원칙

1. **4계층 DAG 분해**: 목표 시험 범위(`target`)에서 출발해 `midterm`(직전 단원) → `foundation`(핵심 학부 선수) → `math_base`(최하위 수학·물리 기초)까지 **최소 2~3단계 아래로** 선수 간선을 잇는다.
2. **15~30초 초소형 문항(Micro-Probe)**: 긴 손계산 대신 핵심 판단 1개만 찌르는 개념 문항으로 만든다. 계산에 2분 이상 걸리면 사전 진단이 아니라 시험이 된다.
3. **오개념 태그 연결**: 오답 보기마다 `misconceptions` 배열에 짧은 식별자(예: `"central-diff-is-first-order"`)를 붙인다(정답 자리는 `null`). 진단에서 걸린 오개념은 이후 수업의 첫 비교 그림(`hero`/`Sweep`)과 `review.prose[].misread`의 직접 표적이 된다.
4. **“모름 / 기억 안 남” 버튼은 엔진이 자동 제공**: 보기 목록에 `"모름"`을 직접 넣지 않는다. 브라우저와 CLI가 항상 별도 버튼으로 제공해 4지선다 찍기로 인한 거짓 양성(False Positive)을 막는다.
5. **표기 규칙**: `prompt`, `options`, `explain`, `name` 어디에도 `t_f`, `x_1`, `p^T` 같은 원시 수식 표기를 `$...$` 밖에 노출하지 않는다.

## 2. 실행 방식 (모드 A / 모드 B)

### 모드 A — 단일 오프라인 진단 웹앱 (`diagnostic.html`, 권장)
수식이 많거나 10개 이상 개념을 진단할 때 쓴다.

```sh
python3 scripts/diagnostic.py diagnostic.json --check
python3 scripts/render.py diagnostic.json --diagnostic diagnostic.html
node scripts/check-browser.cjs diagnostic.html
```

1. 사용자가 로컬 브라우저에서 `diagnostic.html`을 열어 응시한다.
2. 오답이나 **모름 / 기억 안 남**을 누르면 엔진이 자동으로 **그 직전 선수 개념으로 한 단계 내려가** 확인한다.
3. 완료 화면의 **지식 지도 SVG**와 **[진단 결과 복사 (`learner-profile.json`)]** 결과를 에이전트에 전달한다.

### 모드 B — 채팅 내 적응형 인터뷰 (`--step`)
단편 수업이거나 HTML을 열기 번거로울 때, 에이전트가 `diagnostic.py --step`으로 한 문항씩 꺼내 사용자에게 묻는다(항상 `"모름 / 기억 안 남"` 선택지 포함).

```sh
python3 scripts/diagnostic.py diagnostic.json --step session.json
python3 scripts/diagnostic.py diagnostic.json --step session.json --answer dk
```

## 3. `learner-profile.json`을 커리큘럼과 수업에 반영하는 규칙

| 진단 상태 | 확률 기준 | 커리큘럼 분할 | 개별 수업 본문 반영 |
|---|---|---|---|
| **`gap` (구멍 확정)** | $P \le 0.25$ | 목표 단원 전에 **독립 선수 강의(PART 0)**로 분리 배치 | 본문(`p`)에서 처음부터 유도·시각화. `detail` 접힘 안에 숨기기 금지 |
| **`shaky` (기억 흐릿)** | $0.25 < P < 0.85$ | 별도 강의까지는 나누지 않음 | 해당 개념 사용 직전 1~2문단 복습 다리 + `term`/`aside` |
| **`mastered` (숙달)** | $P \ge 0.85$ | 독립 선수 강의 **생략** (전문성 역전 방지) | 바로 활용, 참고 계산만 `detail`에 선택 배치 |
| **`misconceptions`** | 오답 보기 기록 | 관련 단원의 도입 질문에 우선 배치 | `hero` / `Sweep` 반례와 `review.prose[].misread`에 직접 반영 |

수업 원고를 만든 뒤 다음 명령으로 진단 구멍이 접힘(`detail`)에만 숨겨지지 않았는지 교차 점검할 수 있다.

```sh
python3 scripts/diagnostic.py diagnostic.json --check-lesson lesson.json --profile learner-profile.json
```

> 이 진단은 수업의 출발점과 분할 폭을 맞추기 위한 빠른 배치 도구다. 학업 성취도를 판정하는 표준화 시험이 아니다.
