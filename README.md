# Engineering Visual Lesson

공학 교재와 강의 노트를 한국어로 풀어 쓰고, 수식 전개와 그래프를 한 화면에서 따라갈 수 있는 오프라인 HTML 수업을 만드는 에이전트 스킬입니다. 처음부터 스크롤만 해도 핵심 설명을 읽을 수 있습니다. 궁금한 기호를 짚거나 숫자를 바꿔 보면 같은 식이 어떻게 달라지는지 확인할 수 있습니다.

이 저장소는 스킬 **v23**를 담고 있습니다. 새 수업 원고에는 **JSON v2** 형식을 사용합니다.

## 수식 읽기

본문에서 앞의 식을 다시 가리킬 때는 ‘가속도 $u$’, ‘속도 변화 $ut$’처럼 이름과 기호를 함께 씁니다. 각 항 아래의 이름을 마우스나 터치, 키보드로 짚으면 자세한 풀이가 열립니다. 전개 구간을 골라 항의 이동과 상쇄를 반복 재생하고, 수치 예에서는 문자식과 대입식을 같은 열에 맞춰 읽을 수 있습니다. [수식 작성 예](references/formulas.md)에서 원고 형식을 확인하세요.

## 에이전트에서 사용하기

이 저장소의 루트가 스킬 폴더입니다. 사용 중인 에이전트가 인식하는 스킬 경로에 `engineering-visual-lesson`이라는 이름으로 복제하세요. 직접 경로를 지정할 때는 에이전트가 [SKILL.md](SKILL.md)를 읽도록 하면 됩니다.

> $engineering-visual-lesson 첨부한 회로이론 노트로, 같은 1초 동안 축전기에 쌓이는 전하가 왜 점점 줄어드는지 설명해 줘. 식에 실제 숫자를 넣어 보고, 저항을 바꾸면 어떻게 되는지 연습할 수 있게 원고와 오프라인 HTML을 만들어 줘.

## 예제 수업 만들기

Python 3.9 이상에서 저장소 루트를 기준으로 실행합니다. HTML 생성에는 Python 표준 라이브러리와 저장소에 포함된 파일만 사용합니다.

```sh
python3 scripts/render.py references/charging.json --check
python3 scripts/render.py references/charging.json --focus
python3 scripts/render.py references/charging.json lesson.html
```

만들어진 `lesson.html`을 브라우저에서 열면 됩니다. 수업을 수정하려면 [RC 회로 예제](references/charging.json)를 작업 폴더에 복사한 뒤 [원고 규격](references/manuscript.md)에 맞춰 편집하세요.

## 검증

```sh
python3 scripts/selftest.py
```

Node.js, Playwright, Chrome 또는 Chromium이 준비된 환경에서는 직접 만든 수업을 다음 명령으로 검사할 수 있습니다.

```sh
node scripts/check-browser.cjs lesson.html
```

브라우저 검사는 다섯 가지 화면 폭에서 수식과 페이지의 넘침, 외부 요청, 슬라이더와 연습 문제 동작을 확인합니다. 수식의 가정과 정답의 타당성은 [검토 절차](references/evaluation.md)에 따라 원자료와 대조합니다.

## 작성 가이드

- [수업의 흐름과 설명 방법](references/teaching.md)
- [조절 가능한 원리 그림](references/model.md)
- [원고 검토와 검산 기록](references/review.md)
- [이전 원고 형식](references/legacy.md)
