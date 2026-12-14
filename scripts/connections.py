"""Check local references. Keep each member an ordinary authored v2 block."""
import re

INK = {'blue':('blue','sea'), 'orange':('rust','sand'), 'violet':('violet','mist')}
PICK = re.compile(r'\\pick\{[A-Za-z][\w-]*\}\{')

def bare(tex):
    """Strip grouping introduced by pick, preserving ordinary TeX braces."""
    out, stack = [], []
    i = 0
    while i < len(tex):
        match = PICK.match(tex, i)
        if match:
            stack.append(True)
            i = match.end()
            continue
        if tex.startswith(('\\{','\\}'), i):
            out.append(tex[i:i+2])
            i += 2
            continue
        c = tex[i]
        if c == '{':
            stack.append(False)
        if c == '}' and stack and stack.pop():
            i += 1
            continue
        out.append(c)
        i += 1
    return re.sub(r'\s+', '', re.sub(r'\\evcut\b', '', ''.join(out)))


def passages(doc):
    for s in doc['sections']:
        blocks = s['blocks']
        for j,b in enumerate(blocks):
            if 'links' in b:
                chart, eq, film = (blocks[j+1:j+4]+[None]*3)[:3]
                yield (s['id']+' #'+str(j+1), b, chart, eq,
                       film if film and film.get('type')=='transform' else None)


def check_sync(doc):
    """Sharing a reading variable is explicit, local to one section."""
    for s in doc['sections']:
        registered={}
        for i,b in enumerate(s['blocks']):
            if 'sync' not in b:
                continue
            key=b['sync']
            if type(key)!=str or not re.fullmatch('[a-z][a-z0-9-]{0,39}',key):
                raise ValueError(s['id']+' · sync에 조건 이름을 영문 소문자로 씁니다.')
            fig=s['blocks'][i+1]
            axis=fig.get('sweep',{})
            signature=(fig['control'],fig['start'],[f['value'] for f in fig['modes'][0]['frames']],
                       axis.get('at'),axis.get('display'),axis.get('ends'))
            registered.setdefault(key,[]).append(signature)
        for key,items in registered.items():
            if len(items)<2 or any(row!=items[0] for row in items):
                raise ValueError(s['id']+' · sync '+key+' · 두 그림 이상에 조작할 양, 조건 이름과 순서, 기본값을 맞추세요.')


def validate(item):
    where, para, fig, eq, film = item
    def check(ok,why):
        if not ok:
            raise ValueError(where+' · 연결 · '+why)
    check(fig and eq and fig['type']=='experiment' and eq['type']=='equation',
          'links 문단 바로 뒤에 experiment와 equation을 차례로 두세요.')
    check(len(fig['modes'])==1 and not any(k in fig for k in ('drag','trace')),
          '한 문단은 한 비교만 담습니다. 추가 실험은 별도 블록에 두세요.')
    mode = fig['modes'][0]
    states = mode['frames']
    check(2<=len(states)<=4 and len({f['value'] for f in states})==len(states),
          '2~4가지 조건에 서로 다른 짧은 이름을 붙이세요.')
    check(len(mode['stops'])==len(states) and
          all(x==dict(label=f['value'],index=i) for i,(x,f) in enumerate(zip(mode['stops'],states))),
          '대표 지점은 모든 조건을 순서와 이름까지 일치시킵니다.')
    check('mobileTex' not in eq,'한 식을 작은 화면에서도 같은 항으로 읽게 나누세요.')
    links = para['links']
    check(isinstance(links,dict) and 1<=len(links)<=3,'관찰할 항 1~3개를 정하세요.')
    parts = [p for p in eq['parts'] if not p.get('op')]
    check(all('explain' in p for p in parts),'각 항 밑에 풀이를 둡니다.')
    check('**' not in para['text'],'연결 문단의 강조는 실제 표식에 맡깁니다.')
    colors = set()
    spans = []
    for tag,word in links.items():
        check(isinstance(tag,str) and re.fullmatch(r'[a-z][a-z0-9-]{0,30}',tag)
              and not tag.endswith('-label'),'짧은 영문 표식 이름이 필요합니다.')
        check(isinstance(word,str) and word.strip() and len(word)<=12 and '$' not in word,
              tag+' 짧은 한글 이름을 적으세요.')
        hits = [p for p in parts if p['note']==word]
        check(len(hits)==1, word+'과 같은 이름의 항이 식에 정확히 하나 있어야 합니다.')
        part = hits[0]
        tone = part.get('tone')
        check(tone in INK and tone not in colors,word+'에 고유한 blue, orange, violet을 지정하세요.')
        colors.add(tone)
        ref = word+' $'+part['tex']+'$'
        check(para['text'].count(ref)==1 and para['text'].split(ref)[0].count('$')%2==0,
              '문장에 같은 이름과 식을 한 번 병기하세요. '+ref)
        start = para['text'].index(ref)
        check(all(right<=start or start+len(ref)<=left for left,right in spans),word+' 인용 구절 중복')
        spans.append((start,start+len(ref)))
        for f in states:
            marks = {m[1]:m for m in fig['base']+f['marks'] if m[1]}
            mark, title = marks.get(tag), marks.get(tag+'-label')
            prefix = f['value']+' · '+word+' · '
            check(mark and mark[0] not in ('label','prop'),prefix+tag+' 이름의 도형을 짚을 수 없습니다.')
            check(title and title[0]=='label' and title[4]==word,
                  prefix+tag+'-label에 같은 이름을 쓰세요.')
            ink = mark[{'line':6, 'box':6, 'point':4, 'area':3, 'path':3}[mark[0]]]
            check(title[5]==INK[tone][0] and ink in INK[tone],prefix+'식과 표식의 강조가 어긋났습니다.')
    if film:
        check(all('meanings' in m for m in film['moves']),'각 변환에 바뀐 항의 뜻을 둡니다.')
        left,right = film['moves'][-1]['next']
        check(bare(left+'='+right)==bare(''.join(p['tex'] for p in eq['parts'])),
              '마지막 변환 결과와 문장의 식이 다릅니다. 부호와 항 순서를 확인하세요.')


# Editing prompts for prose outside a passage. These are not acceptance tests:
# "오른쪽" can mean a physical direction, and "점선" may introduce a legend.
BACKREF = re.compile(
    r'(?:앞의?|앞서|위의?|아래의?|방금|이|그|저|다음|여기서)\s+(?:본\s+|구한\s+|나온\s+)?'
    r'(?:그림|그래프|도표|수식|등식|식(?!간|별)|항(?!상)|계수|부호|화살표|괄호|값|넓이)'
    r'|(?:오른쪽|왼쪽|가운데|마지막|첫째|둘째|셋째|[첫두세]\s*번째)\s*(?:항|식|괄호|계수|화살표)'
    r'|왼쪽과 오른쪽|위쪽 넓이|점선|실선|회색 띠|화살표|막대|색칠한|[가세]로축|그래프'
)

def reread(doc):
    """Offer short excerpts for human judgement. Never add code to student HTML."""
    for section in doc['sections']:
        prev = None
        for n, b in enumerate(section['blocks'], 1):
            if b['type'] in ('experiment','equation','transform','plot','derive','model'):
                prev = (n,b['type'])
            if b['type'] != 'p' or 'links' in b:
                continue
            text = b['text']
            cue = BACKREF.search(re.sub(r'\$[^$]+\$', ' ', text))
            if cue:
                last = ('직전 자료 '+prev[1]+' #'+str(prev[0])) if prev else '앞 자료 없음'
                yield f"{section['id']} #{n} · {cue.group()} · {last} · {text}"


def proof(doc):
    found = list(passages(doc))
    if not found:
        yield '연결 문단이 없습니다. 일반 문단만 검토합니다. references/connections.md를 확인하세요.'
    for item in found:
        validate(item)
        where, para, fig, eq, film = item
        yield where+' · '+para['text']
        for tag,word in para['links'].items():
            idx,p = next((i,p) for i,p in enumerate(eq['parts']) if p.get('note')==word)
            yield f"  {word} $"+p['tex']+f"$ ↔ {tag} ↔ 식 조각 {idx+1}"
        for f in fig['modes'][0]['frames']:
            yield '  '+f['value']+' · '+f['note']
        if film:
            yield '  도착식 일치 · '+film['title']
    yield '연결 문단 '+str(len(found))+'개 · 색 없이 읽고, 각 조건과 앞뒤 문장의 주장을 대조하세요.'
    yield '일반 문단의 지시 표현 후보 · 앞 화면을 가리고 가리킨 항과 대상을 짚어 보세요. 자동 오류 판정은 아닙니다.'
    yield from reread(doc)
