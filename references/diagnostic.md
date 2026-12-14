# 전범위 적응형 선수지식 진단 (Adaptive Prerequisite Diagnostic v3)

학습자의 사전 지식이나 중간고사 기억이 불명확한 상태에서 여러 강 분량의 수업을 바로 만들면, **이미 아는 기초를 장황하게 설명(전문성 역전 효과)**하거나 반대로 **실제로 막히는 선수 개념을 1~2문장으로 건너뛰는** 문제가 생긴다.

v3 절차는 **Noisy-AND + Soft-Gate 베이지안 네트워크(정확 Junction-Tree 추론 + `treewidth > 12` 시 Damped Loopy BP)**, **결정 가중 기대 엔트로피 감소(Decision-Relevant EER)**, **전 트랙 커버리지 보장(Stratified Coverage)**, **하위 선수 이진탐색(Prerequisite Bisection)**, **CBM 5응답 + 단답형 소계산 + 자유 메모**를 결합해 전범위를 최하위 기초(`deep_base`)까지 빠짐없이 진단한다.

> 사용자가 *"진단 없이 바로 만들어 줘"* 또는 *"1~3장은 아예 모르니 기초부터 다 쪼개 줘"*처럼 수준을 이미 명확히 지정했다면 이 단계를 강요하지 않고 바로 제작으로 들어간다.

## 1. 전범위 선수 그래프(`diagnostic.json` v3) 설계 원칙

1. **트랙 분할 (`tracks`) — 전범위 누락 방지**:
   - 시험 범위 전체를 3~6개의 핵심 트랙(`tracks: [{id, name}]`)으로 나누고, 모든 노드에 `track`과 대응 강의 번호(`lectures`)를 붙인다.
   - 엔진은 **모든 트랙에서 최소 1문항 이상 직접 응답을 받기 전에는 절대 종료하지 않는다.**
2. **필수(`prereqs`) vs 보조(`softPrereqs`) 간선 분리 — 단일 병목 붕괴 방지**:
   - `prereqs`(필수 선수, $\lambda_{\text{hard}}=0.06$): 아래 개념 없이는 위 개념을 풀 수 없는 강한 의존성(예: `chain-prod-rule` $\to$ `ibp`).
   - `softPrereqs`(보조·유도 경로, $\lambda_{\text{soft}}=0.74$): 정식 유도에는 연결되지만 다른 과목 직관으로 독립 숙달이 가능한 교차 트랙 연결(예: `euler-lagrange` $\dashrightarrow$ `hamiltonian-costate` $\dashrightarrow$ `lqr-feedback` / `pmp-saturation`). 한 트랙이 막혀도 다른 트랙의 목표 단원을 0%로 단정하지 않고 직접 확인한다.
   - 수학적 불변식 $p_{\text{base}}(0.76) < \text{mastered\_th}(0.80)$을 유지하므로, 기초 부모를 맞혔다고 상위 자식 개념을 `mastered`로 잘못 승격하지 않는다.
3. **5계층 바닥 (`deep_base` ~ `target`)**:
   - 목표 시험 범위(`target`)에서 `midterm` → `foundation` → `math_base` → `deep_base`(1변수 미분, 곱·연쇄법칙, 2×2 행렬곱, 닫힌 구간 최솟값 등)까지 내려가며, 막힌 가지의 미확인 필수 조상은 EER 기반 **이진탐색**으로 정확한 단절 지점을 찾는다.
   - 최하단 루트(`prereqs: []`)까지 `gap`이면 `needs_deeper_drill` 플래그를 띄워 2차 심층 기초 드릴을 권한다.
4. **눈치 맞추기 차단 + 확신도(CBM) + 자유 메모**:
   - 절차·계산 노드는 찍기 확률이 사실상 0인 **숫자/분수 단답형(`kind: "short"`, $\eta_{\text{short}}=0.005$)**을 우선 쓰고, 객관식(`kind: "mcq"`)은 `diagnostic.py --check`가 정답 길이 1.8배 초과 편향을 자동 거절한다.
   - **`헷갈림 + 정답`**은 절대 `mastered`로 승격하지 않고 `shaky` 유지 + 선수 확인으로 이어지며, **`확실함 + 오답`**은 `high_confidence_misconceptions`에 최우선 교정 대상으로 기록된다.
   - 모든 문항과 결과 화면에서 학습자가 직접 막힌 이유를 적을 수 있으며(`learner_notes`, `overall_note`), 결과 지도에서는 `직접` vs `추론` 배지를 구분하고 **‘추론’ 카드를 클릭하면 그 단원만 즉시 직접 검증**할 수 있다.
5. **표기 규칙**: `prompt`, `options`, `explain`, `name` 어디에도 `t_f`, `x_1`, `p^T` 같은 원시 수식 표기를 `$...$` 밖에 노출하지 않는다.

## 2. 실행 방식 (모드 A / 모드 B)

### 모드 A — 단일 오프라인 진단 웹앱 (`diagnostic.html`, 권장)

```sh
python3 scripts/diagnostic.py diagnostic.json --check
python3 scripts/render.py diagnostic.json --diagnostic diagnostic.html
node scripts/check-browser.cjs diagnostic.html
```

- 시작 화면에서 **표준 전범위(권장)** 또는 **정밀 전범위(모든 `target` 직접 검증)**를 고를 수 있고, 진행 기록은 브라우저 `localStorage`에 자동 저장된다.
- 완료 화면에서 **전범위 지식 지도 SVG**(추론 노드 클릭 직접 검증 지원)와 **`진단 결과 JSON 복사`** / **`learner-profile.json 저장`**을 제공한다.

### 모드 B — 채팅 내 적응형 인터뷰 (`--step`)

```sh
python3 scripts/diagnostic.py diagnostic.json --step session.json --mode standard
python3 scripts/diagnostic.py diagnostic.json --step session.json --answer dk --note "용어 자체를 모름"
```

## 3. `learner-profile.json` v3을 커리큘럼과 수업에 반영하는 규칙

| 진단 상태 / 필드 | 기준 | 커리큘럼 분할 | 개별 수업 본문 반영 |
|---|---|---|---|
| **`gap` (구멍 확정)** | $P \le 0.22$ | 목표 단원 전에 **독립 선수 강의(PART 0)**로 분리 배치 | 본문(`p`)에서 처음부터 유도·시각화. `detail` 접힘 안에 숨기기 금지 |
| **`shaky` (기억 흐릿)** | $0.22 < P < 0.80$ 또는 `헷갈림+정답` | 별도 강의까지는 나누지 않음 | 해당 개념 사용 직전 1~2문단 복습 다리 + `term`/`aside` |
| **`mastered` (숙달)** | $P \ge 0.80$ (확실) | 독립 선수 강의 **생략** (전문성 역전 방지) | 바로 활용, 참고 계산만 `detail`에 선택 배치 |
| **`coverage` · `evidence`** | `direct` vs `inferred` | `unverified_targets`가 남아 있으면 추가 확인 여부 안내 | 직접 확인된 구멍과 추론된 구멍을 구분해 우선순위 배치 |
| **`high_confidence_misconceptions`** | `확실함 + 오답` | 최우선 교정 대상으로 표시 | `hero` / `Sweep` 반례와 `review.prose[].misread` 첫머리에 직접 교정 |
| **`learner_notes` · `overall_note`** | 학습자 직접 메모 | 막힌 이유에 맞춰 도입 순서 조정 | 학습자가 직접 적은 용어·기호·계산 막힘을 해당 단원 첫 문단에서 풀어 씀 |
| **`needs_deeper_drill`** | 최하단 `deep_base` 구멍 | 2차 심층 드릴 또는 완전 기초편 배치 | 고교·1학년 미적분/행렬 기초부터 쪼개어 시작 |

```sh
python3 scripts/diagnostic.py diagnostic.json --check-lesson lesson.json --profile learner-profile.json
```

> 이 진단은 수업의 출발점과 분할 폭을 맞추기 위한 빠른 배치 도구다. 학업 성취도를 판정하는 표준화 시험이 아니다.
