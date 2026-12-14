"""Author-only v2 reading exercise. Validate quotations, never grade a reader."""
import re

from manuscript import expanded_symbols, keys, label, many, require


MATH = re.compile(r'\$[^$]+\$')
PROMPTS = (
    (r'(?<!\w)(이것|그것|이를(?!테면)|이때|여기서|위 식|그 값|마지막 항|해당 값)', '두 후보를 번갈아 넣어 보세요. 어느 값인가요?'),
    (r'(당연|자명|쉽게 알|대입하면|정리하면|바로 알|따라서|곧바로)', '이 말을 지우고, 다음 줄을 고를 수 있는 이유를 말해 보세요.'),
    (r'(에서만|만으로|일 때만|때에만|한 번에|각각|모든|항상|반드시|절대로|만 0|보장|필요조건|충분조건)', '범위를 옮기거나 거꾸로 읽으면 어떤 예에서 틀릴까요?'),
    (r'(수 없.{0,13}않|않.{0,13}없|아닌.{0,13}아니|안 되.{0,10}않)', '겹부정을 풀고 가능한 경우 하나를 말해 보세요.'),
    (r'(함으로써|에 의한|에 대한.{1,12}의 |됨을|되어진|되어지|하여진|실시된다|수행된다)', '어느 양이 무엇을 바꾸나요? 동사를 앞에 둬 보세요.'),
    (r'(?:\d|[가-힣]|▢)\s+([은는가을를와과]|이(?!(?:\s+[가-힣])))\s', '앞말에 붙는 조사인지 독립된 낱말인지 확인하세요.'),
)


# Compare only complete noun phrases that frequently change during technical
# copy-editing. Never infer the reading of an arbitrary formula or a stem.
NOUN_PARTICLE = re.compile(
    r'(?<![가-힣])(?:위치|속도|가속도|속력|크기|높이|넓이|거리|시각|시간|차이|값|기울기|'
    r'감속|방향|상태|힘|계수|변화량|변화율|변화|비율|비용|수식|함수|입력|출력|목표|'
    r'행렬|벡터|행|열|변수|공변수|온도|질량|시작점|끝점|정답|오차|잔차|제약|조건)'
    r'([은는이가을를과와])(?![가-힣])')


def particle_prompts(prose):
    for i,paragraph in prose:
        plain = MATH.sub('▢',paragraph.replace('**',''))
        for match in NOUN_PARTICLE.finditer(plain):
            word,mark = match[0][:-1],match[1]
            coda = (ord(word[-1]) - ord('가')) % 28
            pair = next(pair for pair in ('은는','이가','을를','과와') if mark in pair)
            suggested = pair[0 if coda else 1]
            if suggested != mark:
                yield f'  #{i} {match[0]} · 조사 후보 {word+suggested} · 이름을 고친 뒤에도 조사가 맞나요?'


def paragraphs(section):
    """Keep section-local block numbers, never descend into optional content."""
    return [(i, block['text']) for i,block in enumerate(section['blocks'],1)
            if block['type']=='p']


def clean(d, text):
    return ' '.join(expanded_symbols(d,text).replace('**','').split())


def excerpt(line, sample):
    # A Korean label inside \text{...} is still part of the hidden formula.
    # Don't accept it as a visible explanation when the formula is covered.
    return [m.start() for m in re.finditer(re.escape(sample),line)
            if line.count('$',0,m.start())%2==0]


def evidence(d):
    """Trace each argument to its own visible prose, not to a feedback string."""
    sections = {s['id']:s for s in d['sections']}
    out = {}
    for n,trial in enumerate(many(d.get('review',{}).get('prose',[]),'review.prose'),1):
        path = 'review.prose '+str(n)
        keys(trial,'section misread entry why limit ask',path=path)
        sid = label(trial['section'],path+'.section')
        require(sid in sections and sid not in out,path+' · 본문 장면 ID를 한 번씩 지정하세요.')
        source = [(i,clean(d,text)) for i,text in paragraphs(sections[sid])]
        cites = {}
        unique = set()
        for key in ('entry','why','limit','misread','ask'):
            loc = path+' '+sid+'.'+key
            sample = clean(d,label(trial[key],loc))
            verbal = MATH.sub('',sample)
            require('$' not in verbal and len(re.findall(r'[^\W\d_]',verbal))>=4,
                    loc+' · 수식을 빼고 읽어도 뜻이 있는 말을 남기세요. 인용할 때 식을 중간에서 자르지 마세요.')
            require(sample not in unique,loc+' · 출발과 이유, 한계, 오해와 다시 물을 내용을 구분하세요.')
            unique.add(sample)
            if key in ('misread','ask'):
                continue
            matches = [(i,line) for i,line in source for _ in excerpt(line,sample)]
            require(len(matches)==1,
                    loc+' · 같은 장면의 펼치지 않은 본문 문단 한 곳에서만 찾을 수 있게 인용하세요.')
            cites[key] = matches[0]
        require(cites['entry'][0] < cites['why'][0],
                path+' · 출발 문단 뒤에서 이유를 찾아 주세요.')
        # "limit" may be an essential condition in the very same paragraph.
        for key in ('entry','why'):
            if cites['limit'][0] == cites[key][0]:
                boundary,other = (clean(d,trial[k]) for k in ('limit',key))
                require(boundary not in other and other not in boundary,
                        path+' · 같은 문단에서도 조건과 근거는 다른 구절로 짚으세요.')
        out[sid] = (trial,cites)
    return out


def reading(d):
    """The no-math pass is diagnostic. Exact formulas belong in the restoration pass."""
    audited = evidence(d) if 'prose' in d.get('review',{}) else {}
    yield '초독 교정 · 제목과 펼침, 해설을 가리고 문단만 읽습니다. ▢는 수식입니다.'
    yield '표시는 재독할 후보입니다. 단어를 일괄 삭제하거나 이해도 점수로 쓰지 마세요.'
    for s in d['sections']:
        sid = s['id']
        prose = paragraphs(s)
        if not prose:
            yield f'\n[{sid}] 독립 문단 없음 · --proof에서 식·그림의 설명을 직접 읽으세요.'
            continue
        yield f'\n[{sid}]'
        if sid in audited:
            trial,cites = audited[sid]
            idx,full = cites['why']
            quote = clean(d,trial['why'])
            pos = excerpt(full,quote)[0]
            gap = full[:pos]+'〔이유를 가림〕'+full[pos+len(quote):]
            j = next(k for k,(i,_) in enumerate(prose) if i==idx)
            yield '  앞뒤 문단만 보고 가린 곳에 어떤 판단이 필요한지 말해 보세요.'
            for i,p in prose[max(0,j-1):j+2]:
                yield '  '+MATH.sub('▢',gap if i==idx else clean(d,p))
            yield '  ▶ 문단의 흐름을 다시 읽습니다.'
        for i,text in prose:
            line = MATH.sub('▢',clean(d,text))
            yield f'  #{i} {line}'
        yield '  → 무엇을 고정했고 무엇을 바꿨나요? 중간 이유 한 줄을 빼면 어디서 막히나요?'
        if sid in audited:
            yield '  다시 묻기 · '+trial['ask']
            yield '  예상 오해 · '+trial['misread']
            for key,name in [('entry','출발'),('why','이유'),('limit','범위')]:
                idx,restored = cites[key]
                yield f'  {name} #{idx} · '+restored
        else:
            yield '  교정 기록 없음 · 필요한 장면에 review.prose를 남길 수 있습니다.'
        yield from particle_prompts(prose)
        for pattern,prompt in PROMPTS:
            hits = [f'#{i} {m[0].strip()}' for i,text in prose
                    if (m:=re.search(pattern,MATH.sub('▢',text.replace('**',''))))]
            if hits:
                yield '  '+', '.join(hits)+' · '+prompt
    yield f'\n인용 대조 {len(audited)}곳 · 수식과 함께 --proof로 다시 읽고 새 조건에서 답을 검산하세요.'
    require(audited,'--prose · 초고를 읽은 뒤 중심 장면에 review.prose를 남기세요.')
    if d.get('collection'):
        missing = [s['id'] for s in d['sections'] if len(paragraphs(s))>=2 and s['id'] not in audited]
        require(not missing,'--prose · 독립된 글 모음에서 교정 근거가 빠진 글 · '+', '.join(missing))

