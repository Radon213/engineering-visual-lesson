# 적응형 선수지식 진단 (Adaptive Prerequisite Diagnostic)

학습자의 사전 지식이나 중간고사 기억이 불명확한 상태에서 여러 강 분량의 수업을 바로 만들면, **이미 아는 기초를 장황하게 설명(전문성 역전 효과)**하거나 반대로 **실제로 막히는 선수 개념을 1~2문장으로 건너뛰는** 문제가 생긴다.

이 절차는 **Knowledge Space Theory (KST)**의 5계층 선수 그래프(DAG)와 **BLIM + CBM 5가지 응답 갱신**(확실 정답 · 헷갈림 정답 · 헷갈림 오답 · 확실 오답 · 모름), **단답형 소계산**, **Half-Split + 즉각 하향 드릴**, **학습자 자유 메모(`learner_notes`)**를 결합해 **8~12문항(3~4분)** 안에 학습자의 정확한 지식 경계(**Knowledge Frontier**)와 구체적인 막힘 이유를 찾아낸다.

> 사용자가 *"진단 없이 바로 만들어 줘"* 또는 *"1~3장은 아예 모르니 기초부터 다 쪼개 줘"*처럼 수준을 이미 명확히 지정했다면 이 단계를 강요하지 않고 바로 제작으로 들어간다.

## 1. 선수 지식 그래프(`diagnostic.json` v2) 설계 원칙

1. **5계층 DAG 분해**: 목표 시험 범위(`target`)에서 `midterm`(직전 단원) → `foundation`(핵심 학부 선수) → `math_base`(대학 기초 수학) → `deep_base`(곱의 미분법·2×2 행렬곱·이산 분산 등 최하위 기초)까지 내려가게 설계한다.
2. **눈치 맞추기 금지 (10~20초 단답 계산 + 균형 객관식)**:
   - 기초·절차 노드는 찍기 확률이 사실상 0인 **숫자/분수 단답형(`kind: "short"`, `skill: "compute"`)**을 우선 사용한다. 흔한 오답 수치에는 `misconceptionValues` 태그를 붙인다.
   - 객관식(`kind: "mcq"`)은 정답 보기만 길어지지 않도록 **모든 보기의 길이와 형식을 맞춘다** (`diagnostic.py --check`가 정답 길이 1.8배 초과 편향을 자동 차단).
3. **확신도 기반 평가(CBM) + “모름” 버튼**:
   - 모든 문항에서 학습자는 **`확실하게 풀었음` / `헷갈림 · 감으로 고름`** 확신도와 **`모름 / 기억 안 남`** 버튼을 선택한다.
   - `헷갈림 + 정답`은 절대 `mastered`로 올리지 않고 `shaky`에 남겨 복습 다리를 확보하며, 직속 선수 개념도 함께 확인한다.
   - `확실함 + 오답`은 `high_confidence_misconceptions`에 별도 기록해 수업 첫 화면에서 최우선 교정한다.
4. **2단계 심층 기초 드릴(`needs_deeper_drill`)**:
   - 최하위 루트 노드(`prereqs: []`)까지 `gap`으로 떨어지면 `learner-profile.json`의 `needs_deeper_drill`에 자동 표시된다. 에이전트는 해당 가지의 더 기초적인 2차 드릴(3~5문항)을 이어 가거나 완전 기초편부터 강의를 생성한다.
5. **학습자 자유 메모(`learner_notes` · `overall_note`)**:
   - 모든 문항과 결과 화면에서 학습자가 *"해밀토니안과 공상태 방정식이 뭔지 전혀 모르겠다"*, *"기호 뜻이 안 읽힌다"*처럼 어디서 막혔는지 말로 남길 수 있다(1탭 빠른 메모 칩 + 자유 입력).
   - 기록된 메모는 `learner-profile.json`의 `learner_notes`와 `overall_note`에 원문 그대로 담긴다. 에이전트는 해당 단원을 쓸 때 이 메모가 지적한 용어·기호·계산 단계를 첫 문단에서 직접 풀어 주고 시작한다.
6. **표기 규칙**: `prompt`, `options`, `explain`, `name` 어디에도 `t_f`, `x_1`, `p^T` 같은 원시 수식 표기를 `$...$` 밖에 노출하지 않는다.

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
python3 scripts/diagnostic.py diagnostic.json --step session.json --answer dk --note "해밀토니안과 공상태 방정식이 뭔지 전혀 모름"
```

## 3. `learner-profile.json`을 커리큘럼과 수업에 반영하는 규칙

| 진단 상태 / 필드 | 기준 | 커리큘럼 분할 | 개별 수업 본문 반영 |
|---|---|---|---|
| **`gap` (구멍 확정)** | $P \le 0.25$ | 목표 단원 전에 **독립 선수 강의(PART 0)**로 분리 배치 | 본문(`p`)에서 처음부터 유도·시각화. `detail` 접힘 안에 숨기기 금지 |
| **`shaky` (기억 흐릿)** | $0.25 < P < 0.80$ 또는 `헷갈림+정답` | 별도 강의까지는 나누지 않음 | 해당 개념 사용 직전 1~2문단 복습 다리 + `term`/`aside` |
| **`mastered` (숙달)** | $P \ge 0.80$ (확실) | 독립 선수 강의 **생략** (전문성 역전 방지) | 바로 활용, 참고 계산만 `detail`에 선택 배치 |
| **`high_confidence_misconceptions`** | `확실함 + 오답` | 최우선 교정 대상으로 표시 | `hero` / `Sweep` 반례와 `review.prose[].misread` 첫머리에 직접 교정 |
| **`learner_notes` · `overall_note`** | 학습자 직접 메모 | 막힌 이유에 맞춰 도입 순서 조정 | 학습자가 *"전혀 모르겠다"*고 적은 용어·기호를 해당 단원 첫 문단에서 물리적 의미부터 풀어 씀 |
| **`needs_deeper_drill`** | 최하단 `deep_base` 구멍 | 2차 심층 드릴 또는 완전 기초편 배치 | 고교·1학년 미적분/행렬 기초부터 쪼개어 시작 |

수업 원고를 만든 뒤 다음 명령으로 진단 구멍이 접힘(`detail`)에만 숨겨지지 않았는지 교차 점검할 수 있다.

```sh
python3 scripts/diagnostic.py diagnostic.json --check-lesson lesson.json --profile learner-profile.json
```

> 이 진단은 수업의 출발점과 분할 폭을 맞추기 위한 빠른 배치 도구다. 학업 성취도를 판정하는 표준화 시험이 아니다.
