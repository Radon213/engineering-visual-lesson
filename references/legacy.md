# 수업 원고

참고 원고 rc-example.json은 잘라서 새 단원으로 바꿀 수 있다. scripts/render.py가 출처, 기호, 시각 자료 배열, 문항과 선택지별 피드백, 중복 장면 ID를 검사한 뒤 assets/reader.html에 원고를 넣는다. 이식 시 스킬 폴더 전체를 복사한다.

| 필드 | 작성 내용 |
|---|---|
| course, section, heading, intro, source | 과목, 절 이름, 제목의 줄 배열, 도입 한 문단, 출처·수업용 조건 |
| symbols | ID별 배열. LaTeX, 읽기, 뜻, 선택적 단위, 예시, 역할 색(state/input/costate) 순서 |
| concepts | 선택 필드. 전문용어를 키로, 현재 예에서의 뜻과 조건을 한두 문장으로 쓴다. 본문의 같은 단어에 밑줄과 도움말이 붙는다. |
| hero, figures | 첫 그림 ID와 그림 사전. 각 그림에 title, description, axes 두 개, x가 증가하는 수치 쌍 points를 넣는다. start는 처음 볼 행 번호이다. 그림은 사이를 직선으로 연결하므로 불연속을 연속 변화처럼 쓰지 않는다. |
| scenes | 소문자 ID, 제목, 선택적 짧은 nav, blocks 배열 |
| related | 선택적으로 주변 수업을 가리키는 [이름, 상대 HTML 경로] 쌍 |
 
블록 type은 lead, p, h3, ref, formula, derivation, drawer, visual, question, answer 중 하나다. 앞의 네 가지는 text를 쓴다. formula는 label, LaTeX 문자열 목록 lines, 변형 이유 why를 쓴다. drawer는 title과 하위 blocks를, visual은 그림 name을 쓴다. question은 title, options, 0부터 세는 정답 correct, 선택지마다 적은 feedback을 쓴다.

본문에서 **강조**와 달러 기호로 감싼 인라인 수식을 지원한다. 수식 안에서 @ID를 쓰면 사전에서 LaTeX와 설명을 가져온다. 등록된 LaTeX 기호도 자동으로 연결한다. 독립 뷰어는 표본 곡선과 슬라이더를 제공한다. 운동 모형을 다시 풀거나 여러 그래프를 동기화해야 하는 단원은 프로젝트의 LessonPage에 전용 React 그림을 등록하고, 해당 원고에서 visual로 부른다.

예측 결과가 질문 바로 아래에서 먼저 보이는 경우 question에 predict를 true로 지정하고, 가릴 결과를 같은 장면의 answer 블록 안 blocks에 둔다. 답을 고르거나 건너뛰기를 누르거나 질문을 완전히 지나 읽으면 결과가 열린다.

식의 전개에는 derivation을 쓴다. title은 전개 제목이며 steps에는 각 단계의 title, caption, terms를 넣는다. terms의 항마다 고유한 id와 LaTeX tex가 필요하다. 같은 항이 이동하면 다음 단계에서도 id를 유지한다. 여러 항이 괄호 하나로 모이거나 괄호가 풀릴 때는 새 항의 from에 직전 단계의 원래 id들을 적는다. tone에는 ink, quiet, input, pair가 있다. 역할은 문장에서도 알려 준다. 숫자 대입을 제공하려면 전개에 alternative 버튼 이름을, 값이 달라지는 항에 number 수식을 넣는다. RC 예시의 두 단계에서 전체 형식을 볼 수 있다.

기본 읽기에서는 모든 전개 단계가 정적으로 이어진다. 긴 유도의 경우 derivation의 readingSteps에 본문에서 보여 줄 단계 번호를 0부터 오름차순으로 지정한다. 각 단계의 readingCaption으로 본문 전용 설명을 쓸 수 있다. 전체 단계와 숫자 대입은 ‘항의 이동을 한 단계씩 보기’에 남는다. 일반 문제는 절 끝에 접히며, 본문을 읽는 데 필요한 결론은 기본 그림이나 캡션에서 제공한다.
