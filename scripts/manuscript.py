"""Validate the portable v2 manuscript. Only numeric data reaches the reader."""
import ast
import base64
import json
import math
import re
from decimal import Decimal, localcontext
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    def unique(pairs):
        result = {}
        for name, val in pairs:
            require(name not in result, '중복 키 ' + name)
            result[name] = val
        return result
    return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def compare_value(actual, expected, tolerances, where):
    """An implicit tolerance must never accept a sign reversal at small scales."""
    require(number(expected), where+' expected는 유한한 기대값이어야 합니다.')
    if tolerances:
        absolute, relative = tolerances.get('atol',0), tolerances.get('rtol',0)
        require(all(number(v) and v>=0 for v in (absolute,relative)),
                where+' atol과 rtol에는 음수가 아닌 유한한 수를 쓰세요.')
        limit = max(absolute,relative*abs(expected))
        require(number(limit),where+' 허용차가 너무 큽니다. 단위와 자릿수를 확인하세요.')
    else:
        # Keep the historical absolute bound for large numbers. Near zero
        # demand the same accuracy *relative to the requested quantity*.
        limit = min(1e-6,1e-6*abs(expected))
    hint = ' · 기대값 0 근처의 반올림 오차는 단위에 맞는 atol을 명시하세요.' if not expected else ''
    require(abs(actual-expected) <= limit,
            f'{where} 계산값 {actual} 기대값 {expected} 허용차 {limit}'+hint)


def checked_formula(expr, variables, where):
    try:
        return formula(expr,variables)
    except (SyntaxError, TypeError, ValueError, ArithmeticError) as exc:
        raise ValueError(f'{where} 계산식 {expr!r} · 정의역·단위·수식을 확인하세요. {exc}') from exc


def formula(expr, variables):
    """Evaluate a small numeric expression without eval, imports, attributes or indexing."""
    require(isinstance(expr, str) and 0 < len(expr) <= 320, '계산식 길이')
    root = ast.parse(expr, mode='eval').body
    require(sum(1 for _ in ast.walk(root)) <= 120, '계산식 복잡도')
    def angle(y,x):
        require(x!=0 or y!=0, '길이 0인 벡터의 방향은 정해지지 않습니다.')
        return math.atan2(y,x)

    funcs = dict(sin=math.sin, cos=math.cos, exp=math.exp, sqrt=math.sqrt,
                 log=math.log, log10=math.log10, abs=abs, min=min, max=max,
                 expm1=math.expm1, log1p=math.log1p, hypot=math.hypot, atan2=angle)
    binary = {ast.Add: lambda a,b:a+b, ast.Sub: lambda a,b:a-b,
              ast.Mult: lambda a,b:a*b, ast.Div: lambda a,b:a/b, ast.Pow: math.pow}

    def calc(node):
        if isinstance(node, ast.Name) and node.id in variables:
            v = variables[node.id]
        elif isinstance(node, ast.Constant) and number(node.value):
            v = float(node.value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = calc(node.operand) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in binary:
            v = binary[type(node.op)](calc(node.left), calc(node.right))
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
              and node.func.id in funcs and not node.keywords):
            v = funcs[node.func.id](*(calc(a) for a in node.args))
        else:
            raise ValueError('허용하지 않은 계산식 ' + expr)
        require(number(v), '무한대 또는 정의되지 않는 계산 ' + expr)
        return float(v)
    return calc(root)


def keys(item, required, extra='', path='원고'):
    require(isinstance(item, dict), path + ' 객체 필요')
    missing = set(required.split()) - item.keys()
    unknown = item.keys() - set((required+' '+extra).split())
    require(not missing, path+' 누락 '+', '.join(sorted(missing)))
    require(not unknown, path+' 알 수 없는 필드 '+', '.join(sorted(unknown)))


def many(xs, path, minimum=1):
    require(isinstance(xs, list) and len(xs) >= minimum, f'{path} 배열 최소 {minimum}개')
    return xs


def label(s, path):
    require(isinstance(s, str) and s.strip(), path+' 빈 문자열')
    return s


def plain(s, path):
    """Fields displayed as literal text must not leak manuscript syntax."""
    label(s, path)
    require(not re.search(r'\$[^$]*\$|\\[a-zA-Z]+|(?<!\w)@[A-Za-z]|\*\*.+?\*\*', s),
            path+'은 일반 글자 칸입니다. $…$, @기호, LaTeX, **강조**를 빼고 기호는 Δ, ≈, ²처럼 쓰세요.')


def coordinate_model(b,env,path):
    """Compile a scaled, optionally parameterized construction into numeric coordinates.

    Shape coordinates are in a single shared Cartesian space. No paths, scripts
    or formula source are passed to the browser. Validate every allowed position.
    """
    keys(b,'type title caption bounds panels','probe',path)
    bounds=b['bounds']
    require(isinstance(bounds,list) and len(bounds)==4 and all(number(v) for v in bounds),path+' bounds [왼쪽, 아래, 오른쪽, 위]')
    left,bottom,right,top=bounds
    dx,dy=right-left,top-bottom
    require(number(dx) and number(dy) and dx>0 and dy>0 and 0.6<=dx/dy<=3.5,path+' 같은 축척이 유지되도록 좌표 범위의 가로/세로 비를 0.6~3.5로 지정하세요.')
    values=[None]
    if 'probe' in b:
        probe=b['probe']
        keys(probe,'label values start','observations',path+' probe')
        plain(probe['label'],path+' 조절량과 단위')
        inputs=many(probe['values'],path+' 조절값',2)
        require(len(inputs)<=121,path+' 조절값은 121개까지입니다.')
        values=[formula(v,env) if isinstance(v,str) else v for v in inputs]
        require('q' not in env and len(values)<=121 and all(number(v) for v in values)
                and all(x<y for x,y in zip(values,values[1:])),path+' q는 조절값 전용, values는 오름차순 수치 2~121개')
        require(type(probe['start']) is int and 0<=probe['start']<len(values),path+' probe 시작 인덱스')
        probe['values']=values
        if any(isinstance(v,str) for v in inputs):
            # Keep the unrounded value for coordinates. Increase significant
            # digits if two neighbouring stops would otherwise look identical.
            for digits in range(6,18):
                short=[format(v,f'.{digits}g') for v in values]
                if len(set(short))==len(values):
                    break
            require(len(set(short))==len(values),path+' 조절값의 표시를 구분할 수 없습니다.')
            probe['readouts']=[]
            for token,value,s in zip(inputs,values,short):
                fraction=isinstance(token,str) and re.fullmatch(r'-?\d{1,5}/\d{1,5}',token)
                prefix=token+' ≈ ' if fraction else '≈ '
                probe['readouts'].append(s if float(s)==value else prefix+s)
        if 'observations' in probe:
            messages=many(probe['observations'],path+' 조절할 때의 설명')
            require(len(messages)==len(values),path+' 조절하는 값마다 observations 한 문장 필요')
            for message in messages:
                plain(message,path+' 조절할 때의 설명')
    require(len(many(b['panels'],path))<=3,path+' model은 한 좌표계에 1~3개 장면')
    sizes={'point':2,'label':2,'line':4,'arrow':4,'rect':4,'circle':3,'arc':5}
    def within(x,y,p):
        require(left-dx*1e-9<=x<=right+dx*1e-9 and bottom-dy*1e-9<=y<=top+dy*1e-9,
                f'{p} 좌표 ({x:g}, {y:g})가 bounds 밖입니다.')
    changes=False
    for pane in b['panels']:
        keys(pane,'name alt items','',path)
        plain(pane['name'],path+' 장면 이름')
        plain(pane['alt'],path+' 장면 설명')
        require(len(many(pane['items'],path))<=60,path+' 한 장면의 도형은 60개까지')
        for n,obj in enumerate(pane['items'],1):
            p=f"{path} {pane['name']} 도형 {n}"
            kind=obj.get('kind')
            require(kind in (*sizes,'linepath','polygon'),p+' 알 수 없는 도형')
            keys(obj,'kind coords'+(' text' if kind=='label' else ''),'tone visibleAt'+
                 (' align' if kind=='label' else ' dashed' if kind not in ('point',) else '')+
                 (' fill' if kind in ('rect','circle','polygon') else ''),p)
            if 'visibleAt' in obj:
                show=many(obj['visibleAt'],p+' visibleAt')
                require('probe' in b and all(type(i) is int and 0<=i<len(values) for i in show)
                        and show==sorted(set(show)),p+' visibleAt은 probe 값의 오름차순 인덱스 배열입니다.')
            if kind=='label':
                plain(obj['text'],p+' 글자')
                require(obj.get('align','middle') in ('start','middle','end'),p+' 글자 정렬')
            for prop in ['fill','dashed']:
                require(type(obj.get(prop,False)) is bool,p+' '+prop+'은 참/거짓')
            require(obj.get('tone','ink') in ('ink','blue','orange','purple','muted'),p+' tone')
            raw=many(obj.pop('coords'),p+' coords')
            if kind in sizes:
                require(len(raw)==sizes[kind],p+f' {kind} 좌표 수 {sizes[kind]}개')
            else:
                require((6 if kind=='polygon' else 4)<=len(raw)<=402 and len(raw)%2==0,p+' x,y 쌍을 한 배열에 번갈아 넣으세요.')
            frames=[]
            for v in values:
                local=env if v is None else dict(env,q=v)
                a=[item if number(item) else formula(item,local) for item in raw]
                x,y=a[:2]
                within(x,y,p)
                if kind=='rect':
                    require(a[2]>0 and a[3]>0,p+' 직사각형의 폭과 높이는 양수입니다.')
                    within(x+a[2],y+a[3],p)
                elif kind in ('circle','arc'):
                    r=a[2]
                    require(r>0,p+' 반지름은 양수입니다.')
                    if kind=='circle':
                        within(x-r,y-r,p)
                        within(x+r,y+r,p)
                    else:
                        start,end=a[3:]
                        require(abs(start-end)<=2*math.pi+1e-8,p+' 호의 각도는 라디안으로 한 바퀴 이내')
                        # Include the extrema in addition to both endpoints.
                        low,high=sorted((start,end))
                        quarter=math.pi/2
                        for angle in [start,end,*[j*quarter for j in range(math.ceil(low/quarter),math.floor(high/quarter)+1)]]:
                            within(x+r*math.cos(angle),y+r*math.sin(angle),p)
                elif kind in ('line','arrow','linepath','polygon'):
                    for k in range(2,len(a),2):
                        within(a[k],a[k+1],p)
                frames.append(a)
            if all(a==frames[0] for a in frames):
                obj['coords']=frames[0]
            else:
                changes=True
                obj['frames']=frames
        for index in range(len(values)):
            require(any('visibleAt' not in item or index in item['visibleAt'] for item in pane['items']),
                    f"{path} {pane['name']} 조절 위치 {index}의 그림이 비어 있습니다.")
    require(changes==('probe' in b),path+' 조절량 q가 실제로 좌표를 바꿔야 합니다.')


def symbol_arguments(spellings):
    r"""A symbol receives a multi-token KaTeX annotation in the offline reader.

    A bare x can be a macro argument in TeX, but its annotation cannot.
    Match the reader's longest registered spelling, including explicit @IDs.
    Skip text runs and symbols already grouped, e.g. \dot{x}.
    """
    names=sorted(spellings,key=lambda name:(-len(name),name))
    tokens=re.compile('|'.join([
        r'\\(?:text|begin|end|operatorname)\{[^{}]*\}',r'@[A-Za-z][A-Za-z0-9]*',
        *map(re.escape,names),r'\\[A-Za-z]+']))
    prefix=re.compile(
        r'\\(?:(?:dot|ddot|dddot|ddddot|hat|widehat|bar|vec|tilde|widetilde|check|breve|'
        r'overline|underline|overrightarrow|mathcal|mathit|mathbf|mathrm|mathbb|boldsymbol|'
        r'mathsf|mathscr|mathfrak|sqrt(?:\[[^][]*\])?)'
        r'|(?:[dt]?frac|[dt]?binom)(?:\s*(?:\{[^{}]*\}|[0-9]|[A-Za-z](?=\s)))?)\s*$')

    def wrapped(part,path):
        if not names or '\\' not in part:
            return
        for m in tokens.finditer(part):
            word=m.group()
            if word.startswith('@') or word in spellings:
                before=prefix.search(part,0,m.start())
                if before:
                    raise ValueError(path+' · 기호 풀이를 붙이려면 '+before.group().strip()+
                                     ' 뒤 '+word+'를 중괄호로 감싸세요. 예) '+before.group().rstrip()+'{'+word+'}')
    return wrapped


def check_transform(b,p,txt):
    """An optional replay. One stored equation per line, named occurrences per side."""
    keys(b,'type title start moves','reminder',p)
    if 'reminder' in b:
        for line in many(b['reminder'],p+' 기호와 조건'):
            txt(line,p+' 기호와 조건')
    plain(b['title'],p+' 전개 제목')
    tag=re.compile(r'\\pick\{([a-zA-Z][a-zA-Z0-9_-]{0,39})\}\{')
    def slots(pair,where):
        require(isinstance(pair,list) and len(pair)==2,where+' 좌우변 두 칸 필요')
        found={}
        for side,value in enumerate(pair):
            txt(value,where,True)
            require('\\evcut' not in re.sub(r'\\evcut\b','',value),
                    where+r' \evcut 뒤에는 다음 연산자나 공백이 필요합니다.')
            for cut in re.finditer(r'\\evcut\b',value):
                before,after=value[:cut.start()],value[cut.end():]
                braces=re.sub(r'\\[{}]','',before)
                require(side==1 and before.strip() and after.strip() and
                        braces.count('{')==braces.count('}') and not re.match(r'\s*\\evcut',after),
                        where+r' \evcut은 우변의 최상위 항 사이에 넣으세요.')
            require(not re.search(r'\\(?:html|href|url|includegraphics|def|gdef|edef|xdef|let|newcommand|renewcommand|providecommand)',value),
                    where+' 직접 HTML, 매크로, 외부 참조를 넣지 마세요.')
            require('\\pick' not in tag.sub('',value),where+r' 부분식은 \pick{ID}{수식}으로 표시하세요.')
            for match in tag.finditer(value):
                key=match[1]
                require(key not in found, where+' 같은 식에서 부분식 ID 중복 '+key)
                depth=1
                for token in re.finditer(r'\\[{}]|[{}]',value[match.end():]):
                    depth+=(token[0]=='{')-(token[0]=='}')
                    if not depth:
                        inner=value[match.end():match.end()+token.start()]
                        require(inner.strip(),where+' 빈 부분식 '+key)
                        found[key]=set(tag.findall(inner))
                        break
                require(depth==0,where+' 닫히지 않은 부분식 '+key)
        return found
    def used(values,occurrences,seen,where):
        require(isinstance(values,list) and all(isinstance(k,str) and k in occurrences for k in values),
                where+' 이 식에 없는 부분식')
        for k in values:
            require(k not in seen and not any(t in occurrences[k] or k in occurrences[t] for t in seen),
                    where+' 중복 또는 겹친 부분식 '+k)
            seen.add(k)
    lines=[slots(b['start'],p+' 시작')]
    references=[set()]
    for i,m in enumerate(many(b['moves'],p+' moves'),1):
        q=f'{p} {i}단계'
        keys(m,'title why next paths','group base rule given meanings',q)
        origin=m.get('base',i-1)
        require(type(origin) is int and 0<=origin<i, q+' 출발식 번호가 잘못됐습니다.')
        require(origin==i-1 or 'group' in m,q+' 이전 줄로 돌아갈 때는 새 구간에 이름을 붙이세요.')
        last=lines[origin]
        if 'group' in m: plain(m['group'],q+' 구간')
        if 'rule' in m:
            plain(m['rule'],q+' 조건 이름')
            require(len(m['rule'])<=14,q+' 짧은 조건 이름을 쓰세요.')
        # A term from another equation must be traced from that equation.
        # Its IDs are local to this step and do not change the previous row.
        extra=slots(m['given'],q+' 함께 쓰는 식') if 'given' in m else {}
        require(not set(last).intersection(extra),q+' 앞 식과 함께 쓰는 식에 겹친 ID가 있습니다.')
        require('given' not in m or extra,q+' 함께 쓰는 식에서 출발할 부분식을 지정하세요.')
        plain(m['title'],q+' 제목')
        txt(m['why'],q+' 이유')
        if 'meanings' in m:
            # A short local reading, e.g. x(t) → x(0) + ut. This is
            # intentionally separate from \pick (which may be nested,
            # repeated, or represent a single sign rather than a term).
            pieces=many(m['meanings'],q+' 항의 뜻')
            count=0
            for j,piece in enumerate(pieces):
                title=f'{q} 항의 뜻 {j+1}'
                if isinstance(piece,str):
                    require(piece in ('→','=','+','−','×','÷','·') and
                            0<j<len(pieces)-1 and isinstance(pieces[j-1],list),
                            title+' 연결 기호는 두 항 사이에 쓰세요.')
                    continue
                require(isinstance(piece,list) and len(piece)==3,title+' [기호식, 짧은 뜻, 풀이]를 쓰세요.')
                tex,role,detail=piece
                txt(tex,title+' 식',True)
                require(r'\pick' not in tex and r'\evcut' not in tex,title+' 표시할 식만 쓰세요.')
                plain(role,title+' 뜻')
                require(len(role)<=12,title+' 뜻은 두세 단어로 줄이고 근거는 풀이에 쓰세요.')
                txt(detail,title+' 풀이')
                count+=1
            require(1<=count<=3,q+' 한 동작에서 따라갈 항은 1~3개로 고르세요.')
        this=slots(m['next'],q)
        src,dst=set(),set()
        route_names=set()
        for path in many(m['paths'],q+' paths'):
            keys(path,'from','to cancel label together',q)
            if 'together' in path:
                require(type(path['together']) is bool and 'to' in path,
                        q+' together는 도착항이 있는 경로에 참/거짓으로 씁니다.')
            if len(m['paths'])>1 or 'label' in path:
                plain(path.get('label'),q+' 경로 이름')
                name=path['label'].strip()
                require(name not in route_names and len(name)<=14,q+' 각 경로는 서로 다른 짧은 항 이름을 쓰세요.')
                route_names.add(name)
            require(('to' in path)!=('cancel' in path),q+' 도착 또는 소거 중 하나만 지정하세요.')
            start=many(path['from'],q+' 출발')
            used(start,{**last,**extra},src,q+' 출발')
            if 'cancel' in path:
                require(path['cancel'] in ('0','1') and len(start)>=2,q+' 상쇄는 0, 약분은 1로 연결하고 짝을 표시하세요.')
            else:
                end=many(path['to'],q+' 도착')
                require(len(start)==1 or len(end)==1,q+' 여러 항이 동시에 나뉘고 합쳐지면 두 단계로 나누세요.')
                used(end,this,dst,q+' 도착')
        require(set(extra)<=src,q+' 함께 쓰는 식에 쓰이지 않는 부분식이 있습니다.')
        references[origin].update(src-set(extra))
        references.append(dst)
        lines.append(this)
    for i,(line,used_ids) in enumerate(zip(lines,references)):
        require(set(line)==used_ids, f'{p} {i}행 출발이나 도착에 쓰이지 않는 부분식 '+', '.join(sorted(set(line)-used_ids)))


def validate(d, base):
    keys(d, 'version course title intro goal source conditions symbols sections checks recall',
         'hero constants verify review workbook collection')
    require(type(d.get('collection',False)) is bool,'collection은 참/거짓')
    require(not d.get('collection') or not (d.get('workbook') or d.get('hero')),
            '독립 글 모음은 첫 절에서 시작합니다. collection에는 hero와 workbook을 함께 쓰지 않습니다.')
    require(type(d.get('workbook',False)) is bool,'workbook은 참/거짓')
    require(type(d['version']) is int and d['version'] == 2, 'version은 정수 2')
    constants = d.get('constants', {})
    require(isinstance(constants, dict), 'constants 객체 필요')
    for k,v in constants.items():
        require(re.fullmatch('[A-Za-z][A-Za-z0-9_]*', k) and k not in ['x','pi'] and number(v),
                '상수 이름 또는 값 오류 '+k)
    env = dict(constants, pi=math.pi)
    symbols = d['symbols']
    require(isinstance(symbols, dict), 'symbols 객체 필요')
    seen = set()
    for k,entry in symbols.items():
        require(re.fullmatch('[A-Za-z][A-Za-z0-9]*', k) and isinstance(entry,list)
                and 3 <= len(entry) <= 5, '기호 형식 '+k)
        for val in entry:
            label(val,'기호 '+k)
        for val in entry[1:]:
            plain(val,'기호 '+k+' 풀이')
        require(entry[0] not in seen and '@' not in entry[0], '중복 또는 중첩 기호 '+k)
        seen.add(entry[0])

    wrapped=symbol_arguments(seen)
    def txt(s, path, tex=False):
        label(s,path)
        require(not re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',s), path+' 제어 문자 또는 LaTeX 이스케이프 오류')
        require('$' not in s if tex else s.count('$') % 2 == 0, path+' 수식 $ 구분 확인')
        if not tex:
            require(all('$' not in span for span in s.split('**')[1::2])
                    and all('**' not in span for span in s.split('$')[1::2]),
                    path+' 수식과 강조가 겹칩니다. **설명** $식$처럼 나란히 쓰세요.')
            require(not re.search(r'(?<!\w)@[A-Za-z]',re.sub(r'\$[^$]*\$', '',s)),
                    path+' 기호 @ID는 $...$ 안에서만 사용할 수 있습니다.')
        for part in [s] if tex else s.split('$')[1::2]:
            require(part.strip() and not any(c in part for c in '\n\t\r'), path+' LaTeX 역슬래시를 두 번 쓰세요')
            for key in re.findall(r'@([A-Za-z][A-Za-z0-9]*)',part):
                require(key in symbols, path+' 미등록 기호 @'+key)
            wrapped(part,path)
    plain(d['course'],'course')
    for name in 'title intro goal source conditions recall'.split():
        txt(d[name],name)
    for k,v in symbols.items():
        txt(v[0],k,True)
    for j,test in enumerate(many(d.get('verify',[]),'verify',0)):
        p = 'verify '+str(j)
        keys(test,'expr expected','atol rtol',p)
        measured = checked_formula(test['expr'],env,p)
        compare_value(measured,test['expected'],{k:test[k] for k in ('atol','rtol') if k in test},p)

    def visual(b,p):
        kind = b['type']
        if kind=='experiment':
            from scene import validate_scene
            keys(b,'type title caption height control start base modes','drag trace sweep',p)
            validate_scene(b,p,plain)
        elif kind == 'plot':
            keys(b,'type title caption xLabel yLabel x series','start mode digits reference intervals yDirection markers markerLabel',p)
            xs=many(b['x'],p,2)
            require(len(xs)<=5000 and all(number(x) for x in xs) and
                    all(float(a)<float(b) for a,b in zip(xs,xs[1:])),
                    p+' x는 화면에서 구별되는 오름차순 유한수 2~5000개입니다. 큰 기준값에서의 미세 변화는 기준을 빼고 단위를 표시하세요.')
            require(b.get('mode','line') in ['line','dots','step'],p+' mode')
            if 'markers' in b:
                marks=many(b['markers'],p+' markers')
                require(b.get('mode')!='dots' and all(type(j) is int and 0<=j<len(xs) for j in marks)
                        and all(a<z for a,z in zip(marks,marks[1:])),
                        p+' markers는 선 또는 계단 위에 표시할 서로 다른 오름차순 표본 인덱스입니다.')
            if 'markerLabel' in b:
                require('markers' in b,p+' markerLabel에는 markers가 필요합니다.')
                plain(b['markerLabel'],p+' markerLabel')
            require(b.get('yDirection','up') in ('up','down'),p+' yDirection은 up 또는 down')
            i=b.get('start',0)
            require(type(i) is int and 0<=i<len(xs),p+' start 인덱스')
            n=b.get('digits',3)
            require(type(n) is int and 0<=n<=8,p+' digits')
            if 'reference' in b:
                require(number(b['reference']),p+' reference는 수평 기준값')
            for pair in many(b.get('intervals',[]),p,0):
                require(isinstance(pair,list) and len(pair)==2 and all(type(q) is int for q in pair)
                        and 0<=pair[0]<pair[1]<len(xs),p+' intervals에 비교할 인덱스 쌍 필요')
            for field in ('xLabel','yLabel'):
                plain(b[field],p+' '+field)
            require(len(many(b['series'],p))<=4,p+' 한 그림당 최대 4계열')
            for s in b['series']:
                keys(s,'name','expr values expect end note',p)
                plain(s['name'],p+' 계열명')
                if 'note' in s:
                    txt(s['note'],p+' 계열의 계산 근거')
                require(('expr' in s) != ('values' in s),p+' expr 또는 values 한 가지')
                end=s.get('end',len(xs)-1)
                require(type(end) is int and 1<=end<len(xs),p+' 계열 end는 마지막 유효 표본 번호')
                series_path=p+' '+s['name']
                if 'expr' in s:
                    expr=s.pop('expr')
                    s['values']=[checked_formula(expr,dict(env,x=x),f'{series_path} x={x}') for x in xs[:end+1]]
                    many(s.get('expect'),p+' 계산 곡선 검산 expect',2)
                ys=many(s['values'],p,2)
                require(end+1==len(ys) and all(number(y) for y in ys), p+' 표본 수 또는 유한수 오류')
                indices=set()
                for pair in many(s.pop('expect',[]),series_path+' expect',0):
                    require(isinstance(pair,list) and 2<=len(pair)<=4,series_path+' expect [표본 번호, 기대값, 선택적 atol, 선택적 rtol]')
                    idx,want=pair[:2]
                    require(type(idx) is int and 0<=idx<=end and idx not in indices,series_path+' 검산 인덱스 또는 값')
                    indices.add(idx)
                    compare_value(ys[idx],want,dict(zip(('atol','rtol'),pair[2:])),f'{series_path} x={xs[idx]}')
            require(any(len(s['values'])==len(xs) for s in b['series']),p+' x 전체를 덮는 계열 필요')
            require(all(z<len(b['series'][0]['values']) for _,z in b.get('intervals',[])),p+' 첫 계열 범위 밖의 비교 구간')
            require(len({s['name'] for s in b['series']})==len(b['series']),p+' 중복 계열 이름')
        elif kind=='model':
            coordinate_model(b,env,p)
        elif kind=='compare':
            keys(b,'type title caption unit items','highlight',p)
            plain(b['unit'],p+' 단위')
            bars=many(b['items'],p+' items',2)
            require(len(bars)<=6,p+' 한 번에 비교할 대상은 2~6개입니다.')
            for j,item in enumerate(bars):
                keys(item,'name value','',p+' 막대 '+str(j+1))
                plain(item['name'],p+' 비교 대상 이름')
                require(number(item['value']),p+' 비교값은 유한한 수입니다.')
            require(len({item['name'] for item in bars})==len(bars),p+' 중복된 비교 대상')
            if 'highlight' in b:
                require(type(b['highlight']) is int and 0<=b['highlight']<len(bars),p+' 강조 막대 번호')
        elif kind=='table':
            keys(b,'type title caption columns rows','layout',p)
            require(b.get('layout','auto') in ('auto','matrix'),p+' table.layout은 auto 또는 matrix입니다.')
            columns=many(b['columns'],p,2)
            for s in columns:
                plain(s,p+' 열 제목')
            for row in many(b['rows'],p):
                require(isinstance(row,list) and len(row)==len(columns),p+' 열 개수 불일치')
                for cell in row:
                    txt(cell,p)
        elif kind=='flow':
            keys(b,'type title caption stages','',p)
            for step in many(b['stages'],p,2):
                keys(step,'name why','',p)
                txt(step['name'],p)
                txt(step['why'],p)
        elif kind=='image':
            keys(b,'type title caption file alt','',p)
            plain(b['alt'],p+' 그림 대체 설명')
            asset=(base/label(b.pop('file'),p)).resolve()
            require(base in asset.parents and asset.is_file(),p+' 원고 폴더 안에 있는 그림만 사용')
            mime={'.jpg':'jpeg','.jpeg':'jpeg','.png':'png','.webp':'webp'}.get(asset.suffix.lower())
            require(mime and asset.stat().st_size<=12000000,p+' PNG, JPEG, WebP 12MB 이내')
            raw=asset.read_bytes()
            require((mime=='png' and raw.startswith(b'\x89PNG\r\n\x1a\n')) or
                    (mime=='jpeg' and raw.startswith(b'\xff\xd8\xff')) or
                    (mime=='webp' and raw.startswith(b'RIFF') and raw[8:12]==b'WEBP'),p+' 확장자와 그림 형식 불일치')
            b['src']='data:image/'+mime+';base64,'+base64.b64encode(raw).decode()
        else:
            raise ValueError(p+' 지원하지 않는 시각 자료 '+str(kind))
        txt(b['title'],p)
        txt(b['caption'],p)
    if 'hero' in d:
        visual(d['hero'],'hero')
    # A subhead is a landmark in a text-only or connected collection. It never
    # counts as evidence for the argument in the paragraphs underneath.
    subheads=[]
    def validate_blocks(items, sid, depth=0):
        require(depth <= 3, sid+' 보충 설명은 세 단계까지 허용합니다. 다음 내용은 별도 장면으로 옮기세요.')
        for j,b in enumerate(many(items,sid)):
            p=f'{sid} 블록 {j+1}'
            k=b['type']
            if k=='p':
                keys(b,'type text','aside term more subhead links sync',p)
                require('sync' not in b or 'links' in b,p+' sync는 links 문단에만 붙입니다.')
                if 'links' in b:
                    require(not depth and set(b)-{'sync'}=={'type','text','links'},
                            p+' 연결은 본문 문단에 두고 보충은 연결 뒤에 둡니다.')
                txt(b['text'],p)
                if 'subhead' in b:
                    require(d.get('collection') and depth==0,
                            p+' subhead는 독립된 글 모음의 본문에서만 씁니다.')
                    plain(b['subhead'],p+' subhead')
                    subheads.append(p)
                if 'aside' in b:
                    txt(b['aside'],p)
                if 'term' in b:
                    plain(b['term'],p+' term')
                    segments=re.split(r'\$[^$]+\$|\*\*[^*]+\*\*',b['text'])
                    require('aside' in b and any(b['term'] in segment for segment in segments),
                            p+' term은 일반 문장 속 낱말 그대로 쓰고, aside에 쉬운 뜻을 넣으세요.')
                    require(depth<3,p+' 이 깊이에서는 뜻을 문장에 바로 씁니다.')
                if 'more' in b:
                    require('term' in b,p+' more에는 term과 aside가 필요합니다.')
                    validate_blocks(b['more'],p+' '+b['term'],depth+1)
            elif k=='detail':
                keys(b,'type title blocks','',p)
                plain(b['title'],p+' 보충 질문')
                validate_blocks(b['blocks'],p+' '+b['title'],depth+1)
            elif k=='equation':
                keys(b,'type title parts','mobileTex',p)
                plain(b['title'],p+' equation 제목')
                count=0
                for a in many(b['parts'],p):
                    keys(a,'tex','note tone op explain',p)
                    if 'explain' in a:
                        info=many(a['explain'],p+' explain',3)
                        require(len(info)==3 and 'op' not in a,p+' explain은 설명, 중심 수식, 해석 세 칸입니다.')
                        for j,value in enumerate(info):
                            txt(value,p+' explain',j==1)
                    txt(a['tex'],p,True)
                    if 'op' in a:
                        require(a['op'] is True and 'note' not in a,p+' op는 연산자 전용')
                    else:
                        txt(a['note'],p)
                        count+=1
                    require(a.get('tone','ink') in ['blue','orange','violet','ink','muted'],p+' 항 색')
                require(count>0,p+' 항별 설명 필요')
                if 'mobileTex' in b:
                    for t in many(b['mobileTex'],p):
                        txt(t,p,True)
            elif k=='transform':
                check_transform(b,p,txt)
            elif k=='derive':
                keys(b,'type title steps','numericLabel focusStep',p)
                plain(b['title'],p+' derive 제목')
                alt='numericLabel' in b
                if alt:
                    plain(b['numericLabel'],p+' numericLabel')
                prev=set()
                changed=False
                if 'focusStep' in b:
                    focus=b['focusStep']
                    require(type(focus) is int and 0<=focus<len(b['steps']),p+' focusStep은 0부터 센 전개 줄 번호, 0이면 첫 두 줄을 먼저 보여 줍니다.')
                for index,step in enumerate(many(b['steps'],p,2)):
                    keys(step,'lhs rhs why','op lhsNum whyNum opNum lhsFrom cancel',p)
                    for field in ('lhsFrom','cancel'):
                        if field in step:
                            origins=many(step[field],p+' '+field)
                            require(all(isinstance(o,str) and o in prev for o in origins),p+' '+field+' 직전 항 확인')
                    require('lhsFrom' not in step or step['lhs'],p+' lhsFrom에는 좌변이 필요합니다.')
                    if 'op' in step:
                        plain(step['op'],f'{p} 전개 {index+1}줄 op')
                    if 'opNum' in step:
                        plain(step['opNum'],f'{p} 전개 {index+1}줄 opNum')
                        require(alt and step['opNum'] in ('=','≈','≃','≒','≠','<','>','≤','≥'),
                                p+' opNum은 숫자로 바꾼 줄의 관계 기호입니다. numericLabel과 함께 쓰세요.')
                    for field in ('lhs','lhsNum'):
                        if field in step and step[field]!='':
                            txt(step[field],p,True)
                    txt(step['why'],p)
                    if 'whyNum' in step:
                        txt(step['whyNum'],p)
                    current=set()
                    for a in many(step['rhs'],p):
                        keys(a,'id tex','tone num from',p)
                        tag=label(a['id'],p)
                        require(tag!='$lhs' and tag not in current,p+' 항 ID 중복 또는 예약어 '+tag)
                        current.add(tag)
                        txt(a['tex'],p,True)
                        if 'num' in a:
                            txt(a['num'],p,True)
                        require(a.get('tone','ink') in ['ink','input','quiet','pair','blue'],p+' 전개 색')
                        origins=a.get('from',[])
                        require(isinstance(origins,list) and all(o in prev for o in origins),p+' 바로 윗줄에 없는 항 '+tag)
                    require(index==0 or step.get('lhsFrom') or any(a.get('from') for a in step['rhs']),p+' 어떤 항을 변형했는지 from으로 연결')
                    changed |= 'lhsNum' in step or any('num' in a for a in step['rhs'])
                    prev=current | ({'$lhs'} if step['lhs'] else set())
                require(changed==alt,p+' 숫자 치환과 numericLabel을 함께 지정')
            else:
                visual(b,p)

    ids=set()
    for section in many(d['sections'],'sections'):
        keys(section,'id title blocks','category' if d.get('workbook') or d.get('collection') else '')
        if 'category' in section: plain(section['category'],'목록의 분류')
        sid=section['id']
        require(re.fullmatch('[a-z][a-z0-9-]*',sid) and sid not in ids and
                sid not in ('top','appendix','recall','content-start','root','lesson-data') and
                not ((d.get('workbook') or d.get('collection')) and sid=='library'), '장면 ID 확인 '+sid)
        ids.add(sid)
        txt(section['title'],sid)
        validate_blocks(section['blocks'],sid)
        require(any(b['type']!='detail' for b in section['blocks']),sid+'에는 펼치지 않고도 읽을 수 있는 본문이 필요합니다.')
    for c in many(d['checks'],'checks'):
        keys(c,'prompt options correct feedback revisit','','확인 문제')
        txt(c['prompt'],'문제')
        choices=many(c['options'],'선택지',2)
        require(len(set(choices))==len(choices) and len(choices)==len(many(c['feedback'],'피드백'))
                and type(c['correct']) is int and 0<=c['correct']<len(choices),'선택지 수 또는 정답 인덱스')
        for item in choices+c['feedback']:
            txt(item,'선택지와 피드백')
        require(c['revisit'] in ids,'재학습할 장면 ID '+str(c['revisit']))
    if d.get('workbook'):
        for section in d['sections']:
            require(' · ' in section['title'] and sum(b['type']=='transform' for b in section['blocks'])==1,
                    section['id']+' 전개 모음은 제목을 번호 · 제목으로 쓰고 바로 보이는 전개 하나를 넣습니다.')
        require(ids=={c['revisit'] for c in d['checks']},'전개 모음의 각 장면에 연결된 확인 문제가 필요합니다.')
    from connections import passages, check_sync, validate as check_connection
    pairs=list(passages(d))
    for item in pairs:
        check_connection(item)
    linked={id(fig) for _,_,fig,_,_ in pairs}
    for fig in review_figures(d):
        require('sweep' not in fig or id(fig) in linked,'연속 조절은 본문과 식이 연결된 그림에 둡니다.')
    check_sync(d)
    if d.get('collection'):
        if subheads:
            require(pairs or not any(review_figures(d)),
                    subheads[0]+' subhead는 그림 없는 글 모음이나 연결 문단이 있는 글 모음에 씁니다.')
        require(all(s.get('category') for s in d['sections']),'각 절에 category로 짧은 찾아보기 이름을 적으세요.')
        require(len({s['category'] for s in d['sections']})==len(d['sections']),'중복된 찾아보기 이름')
        require(list(dict.fromkeys(q['revisit'] for q in d['checks']))==[s['id'] for s in d['sections']]
                and len(d['checks'])==len(ids),'모음은 절 순서대로 조건을 바꾼 문제를 하나씩 둡니다.')
    if 'review' in d:
        validate_review(d)
    return d


def review_figures(d):
    """The figure sequence is stable across manuscript and compiled forms."""
    def walk(blocks):
        for b in blocks:
            if b['type'] in ('model','plot','compare','image','experiment'):
                yield b
            yield from walk(b.get('blocks',b.get('more',[])))
    if d.get('hero'):
        yield d['hero']
    for section in d['sections']:
        yield from walk(section['blocks'])


def expanded_symbols(d,text):
    return re.sub(r'@([A-Za-z][A-Za-z0-9]*)',lambda m:d['symbols'].get(m[1],[m[0]])[0],text)


def evidence_lines(d,bridge):
    """Verify that both quotes survive a closed, no-click reading of the lesson.

    Match excerpts from the manuscript or the expanded proofreading view.
    Never look in metadata, optional explanations, answer keys or the audit.
    Their presence, unlike the reasoning between them, is mechanically testable.
    """
    keys(bridge,'claim support test',path='review.bridge')
    def normalize(s):
        return ' '.join(expanded_symbols(d,s).replace('**','').split())
    source=[normalize(re.sub(r'^(?:##? |\[\w+\] |\d+\. )','',s.strip()))
            for s in reading_path(d,main_only=True)]
    hits=[]
    for key in ('claim','support'):
        where='review.bridge.'+key
        quote=normalize(label(bridge[key],where))
        matches=[i for i,s in enumerate(source) if quote and quote in s]
        require(matches,where+' · 기본 경로에서 찾지 못했습니다. --proof의 본문에서 직접 인용하세요.')
        hits.append(matches)
    require(normalize(bridge['claim'])!=normalize(bridge['support']),
            'review.bridge · 결론과 근거가 같습니다.')
    pair=next(((i,j) for i in hits[0] for j in hits[1] if source[i]!=source[j]),None)
    require(pair,'review.bridge · 서로 다른 두 줄에서 결론과 근거를 찾으세요.')
    trial=normalize(label(bridge['test'],'review.bridge.test'))
    require(trial and all(trial!=normalize(bridge[k]) for k in ('claim','support')),
            'review.bridge.test · 조건 하나를 바꾼 결과를 적으세요.')
    return tuple(source[i] for i in pair)


def check_explanations(d,questions):
    """Trace each reported sticking point to the actual first-reading text.

    A label, formula, hidden note, numeric toggle, solution or audit cannot
    supply the missing explanation. Whether a sentence explains the step
    convincingly remains a judgement for the author and reviewer.
    """
    def visible():
        for section in d['sections']:
            for b in section['blocks']:
                if b['type']=='p':
                    yield b['text']
                if 'caption' in b:
                    yield b['caption']
                for step in b.get('steps',[]):
                    yield step['why']
                for part in b.get('parts',[]):
                    if part.get('note'):
                        yield part['note']
                for stage in b.get('stages',[]):
                    yield stage['why']
                for row in b.get('rows',[]):
                    yield from row
    def clean(s):
        return ' '.join(expanded_symbols(d,s).replace('**','').split())
    prose=[clean(x) for x in visible()]
    seen=set()
    for i,pair in enumerate(many(questions,'review.questions'),1):
        path=f'review.questions {i}'
        keys(pair,'ask because',path=path)
        ask=clean(label(pair['ask'],path+' ask'))
        reason=clean(label(pair['because'],path+' because'))
        require(ask and ask not in seen,path+' 원문의 서로 다른 막힘을 적으세요.')
        seen.add(ask)
        require(reason!=ask and re.search(r'[^\W\d_]',re.sub(r'\$[^$]*\$','',reason))
                and any(reason in s for s in prose),
                path+' · because는 보충과 수치 전환을 닫은 본문에서 이유를 말해 주는 문장 일부를 그대로 인용하세요.')


DESIGN = {'belief':'예상 오해','contrast':'갈리는 관찰','alternative':'다른 표현의 한계',
          'fixed':'통제할 조건','without':'그림을 빼면 필요한 추론'}


def visual_review(d):
    """Check the decision trail, NOT whether the instruction is effective."""
    pairs=list(review_figures(d))
    require('review' in d,'--visual · review에 그림을 고른 이유와 검산을 적으세요.')
    omitted=d['review'].get('omitted',[])
    if not pairs:
        require(omitted,'--visual · 그림을 생략한 경우 review.omitted에 더 간단한 근거를 적으세요.')
        yield '그림 없음 · 식과 글만으로 핵심 차이를 가리킬 수 있는지 읽어 보세요.'
    for trial in omitted:
        yield '생략한 후보 · '+trial['section']+' · '+trial['candidate']
        yield '  선택 근거 · '+trial['reason']
        yield '  대신 읽을 문장 · '+trial['evidence']
    for i,(fig,row) in enumerate(zip(pairs,d['review']['figures']),1):
        title=f"{i} · {fig['title']}"
        require('design' in row,title+' · review.figures에 design이 필요합니다.')
        yield title
        for k,v in DESIGN.items():
            yield '  '+v+' · '+row['design'][k]
        yield from figure_evidence(fig)
        yield '  본문에 남는 결론 · '+fig['caption']
        yield '  경계 · '+row['edge']
    yield '기록 검사가 끝났습니다. 글을 가린 첫 화면과 그림을 뺀 본문을 각각 읽고 직접 판정하세요.'


def validate_review(d):
    """Check coverage, not truth. Never copy this author-only field into HTML."""
    r=d['review']
    keys(r,'premise limit figures checks','bridge questions lookups omitted prose',path='review')
    if 'prose' in r:
        from prose import evidence
        evidence(d)
    if 'omitted' in r:
        for trial in many(r['omitted'],'review.omitted'):
            p='review.omitted'
            keys(trial,'section candidate reason evidence',path=p)
            wall=next((s for s in d['sections'] if s['id']==trial['section']),None)
            require(wall,p+' · 본문 장면 ID를 확인하세요.')
            words=[label(trial[k],p+'.'+k).strip() for k in ('candidate','reason','evidence')]
            require(len(set(words))==3,p+' · 후보와 생략 이유, 이를 대신하는 문장을 구분하세요.')
            require(any(words[2] in b['text'] for b in wall['blocks'] if b['type']=='p'),
                    p+' · 본문에서 그림을 대신하는 문단의 일부를 그대로 인용하세요.')
    if 'lookups' in r:
        titles=[b['title'] for _,b,_ in body_tables(d)]
        uses=r['lookups']
        require(isinstance(uses,dict),'review.lookups · 표 제목과 그 자리에서 찾아야 하는 값이 필요합니다.')
        for title,task in uses.items():
            require(titles.count(title)==1,'review.lookups · 첫 화면(hero) 또는 펼쳐진 본문 표 하나의 제목을 그대로 사용하세요. 접힌 표는 제외합니다. '+str(title))
            require(label(task,'review.lookups').strip()!=title.strip(),'review.lookups · 실제로 찾을 행과 열을 적으세요.')
    if 'bridge' in r:
        evidence_lines(d,r['bridge'])
    if 'questions' in r:
        check_explanations(d,r['questions'])
    label(r['premise'],'review.premise')
    label(r['limit'],'review.limit')
    figures=list(review_figures(d))
    names=', '.join(f['title'] for f in figures)
    require(len(many(r['figures'],'review.figures',0))==len(figures),
            f'review.figures · 실제 그림 순서대로 {len(figures)}개 · {names}')
    for i,(figure,test) in enumerate(zip(figures,r['figures']),1):
        path=f"review.figures {i} · {figure['title']}"
        keys(test,'setup edge','design',path)
        if 'design' in test:
            design=test['design']
            keys(design,' '.join(DESIGN),path=path+' design')
            statements={label(design[key],path+' '+key).strip() for key in DESIGN}
            require(len(statements)==len(DESIGN),path+' 예측과 관찰, 대안, 통제 및 제거 검사를 구분하세요.')
        label(test['setup'],path+' setup')
        label(test['edge'],path+' edge')
        require(test['setup'].strip()!=test['edge'].strip(),path+' 조건과 경계 대조를 나눠 적으세요.')
    require(len(many(r['checks'],'review.checks'))==len(d['checks']),
            'review.checks · 각 문제의 변형과 선택지 검산이 필요합니다.')
    for i,(q,test) in enumerate(zip(d['checks'],r['checks']),1):
        path=f'review.checks {i}'
        keys(test,'change options','feasible retained',path=path)
        label(test['change'],path+' change')
        if 'feasible' in test:
            setup=label(test['feasible'],path+' feasible').strip()
            require(setup!=test['change'].strip(),path+' 새 조건을 원래 법칙에 대입해 성립 여부를 확인하세요.')
        if 'retained' in test:
            retained=label(test['retained'],path+' retained').strip()
            require(retained not in (test['change'].strip(),test.get('feasible','').strip()),
                    path+' 바꾸지 않은 조건이 새 문제에서도 성립하는 근거를 따로 적으세요.')
        notes=many(test['options'],path+' options')
        require(len(notes)==len(q['options']),path+' 정답과 오답을 각각 대조하세요.')
        for j,note in enumerate(notes,1):
            label(note,f'{path} 보기 {j}')
        require(len({s.strip() for s in notes})==len(notes),path+' 보기별 수치나 성립 조건을 구분하세요.')


def stated_claims(d):
    """Omit distractors: they are expected to be false."""
    yield '제목',d['title']
    for key,entry in d['symbols'].items():
        yield '기호 @'+key,' '.join(entry[2:])
    yield from examples_in_lesson(d,split=True)
    for i,q in enumerate(d['checks'],1):
        ix=q['correct']
        yield f'연습 {i} 정답',q['options'][ix]
        for j,s in enumerate(q['feedback'],1):
            yield f'연습 {i} 해설 {j}',s


_exposed_index=re.compile(
    r'(?<![A-Za-z0-9_])[A-Za-zΑ-Ωα-ω∂]{1,2}\*?'
    r'(?:\^\([+-]?\d+\)|[_^]\{[A-Za-z0-9*+-]+\}|_[A-Za-z0-9](?![A-Za-z0-9_]))')


def raw_notation(d):
    """Look for likely unrendered TeX, not ordinary source_code names.
    A programming lesson may intentionally show notation. Advise, don't reject.
    """
    seen=set()
    for where,words in stated_claims(d):
        for line in words.splitlines():
            text=re.sub(r'\$[^$]*\$',' ',line)
            problem=re.search(r'(?:[_^]\{[^}]+\}|(?<!\*)\*_[A-Za-z0-9]|\\[A-Za-z]{2,})',text)
            problem=problem or _exposed_index.search(text)
            if problem and where not in seen:
                seen.add(where)
                yield where,text[max(0,problem.start()-12):problem.end()+20].strip()
                if len(seen)>=3:
                    return


def printed_precision(d):
    """Keep a table row or numerical reason intact. Avoid matching numbers
    from a different statement blindly, or stopping at the first decimal."""
    possible={}
    for where,words in stated_claims(d):
        for line in words.splitlines():
            if not re.search(r'\d+\.\d{3,}',line):
                continue
            if not re.search(r'정확|참값|참해|정밀|반올림\s*(?:없|전|하[지기])|오차 (?:없|0)|일치',line):
                continue
            rank=2*bool(re.search(r'참값|참해|반올림 (?:없|전)|정확한|정확히',line))
            rank+=not bool(re.search(r'≈|\\approx|보여|표시|근삿값|근사값',line))
            if where not in possible or possible[where][0]<rank:
                possible[where]=(rank,line)
    for where,(_,line) in sorted(possible.items(),key=lambda kv:-kv[1][0])[:3]:
        yield where,line


def notation_checks(d):
    """Require an explicit presentation choice, never infer numerical truth.

    Limit index checks to fields that typeset inline math. A lone x_i might be
    an identifier. Do not turn literal code or a file name into a formula.
    """
    yield from transition_checks(d)
    yield from measurement_grids(d)
    for where,_,phrase,identified in grouped_references(d):
        if not identified:
            yield (f'{where} · 위치로만 짚은 항 · {phrase}\n'
                   '  가리키는 항의 이름이나 식을 같은 문장에 붙이거나, 위치 표현을 빼고 그 항들만 갖는 성질로 설명하세요.')
    for figure in review_figures(d):
        if figure['type']!='plot':
            continue
        for name,values in [('xLabel',figure['x']),('yLabel',[y for s in figure['series'] for y in s['values']])]:
            title=figure[name]
            eps=1e-12*max(map(abs,values))
            if (min(values)<-eps and re.search(r'크기|절댓값|절대값',title)
                    and not re.search(r'변화|오차|증감|편차|차이|차분|부호|비교|빼기|로그|dB|기준|잔차|미분|차감|차이율|상대',title)):
                yield f"{figure['title']} · {title} · 음수 표본 {min(values):.6g}이 있습니다. 방향을 갖는 양이면 크기 대신 부호와 기준 방향을 읽을 수 있게 하세요."
    def prose():
        yield '제목',d['title']
        yield '도입',d['intro']
        for s in d['sections']:
            yield f"{s['id']} 제목",s['title']
            for i,b in enumerate(s['blocks'],1):
                key=f"{s['id']}#{i}"
                if b['type']=='p':
                    yield key,b['text']
                if b['type']=='experiment' and b.get('text'):
                    yield key+' 연결 문단',b['text']
                if b['type']=='table':
                    for ci,col in enumerate(b['columns'],1):
                        yield f'{key} 열 {ci}',col
                    for ri,row in enumerate(b['rows'],1):
                        for ci,cell in enumerate(row,1):
                            yield f'{key} {ri}행 {ci}열',cell
                for field in ('title','caption','control'):
                    if isinstance(b.get(field),str) and b[field]:
                        yield f'{key} {field}',b[field]
                for j,step in enumerate(b.get('steps',[]),1):
                    for field in ('why','whyNum'):
                        if field in step:
                            yield f'{key} {j}줄 {field}',step[field]
        for i,q in enumerate(d['checks'],1):
            yield f'연습 {i}',q['prompt']
            for j,item in enumerate(q['feedback'],1):
                yield f'연습 {i} 해설 {j}',item
    raw_math=re.compile(
        r'(?<![A-Za-z0-9_\\])(?:'
        r'[A-Za-zΑ-Ωα-ω∂δΔ]_(?:\{[^{}]+\}|[A-Za-z0-9]{1,3})'
        r'|[A-Za-zΑ-Ωα-ω∂δΔ]\^(?:\{[^{}]+\}|\*|[0-9T])'
        r')(?![A-Za-z0-9_])')
    dup_ko=re.compile(r'(?<![가-힣])(?:([가-힣]{2,}\s+[가-힣]{2,})\s+\1|([가-힣]{2,})\s+\2(?![가-힣]))')
    for where,line in prose():
        plain=re.sub(r'\$[^$]*\$',' ',line)
        if not re.search(r'코드|파일명|파일 이름|변수명|변수 이름|문자열|식별자|원시 표기|연산자|명령어|레지스터|핀 이름|JSON|HTML|CSS|Python',plain):
            hit=next((m for m in _exposed_index.finditer(plain) if '{' in m[0] or '^(' in m[0]),None)
            if not hit and re.search(r'[가-힣δΔ∂≤≥±]',plain):
                hit=raw_math.search(plain)
            if hit:
                yield f'{where} · {hit[0]} 그대로 노출 · 의미를 말로 읽거나 $...$ 안에서 조판하세요. 소스 코드라면 본문에 용도를 밝히세요.'
        if where.endswith('연결 문단') or '#' in where and not any(k in where for k in ('열','title','caption','control')):
            dup=dup_ko.search(plain.replace('**',''))
            if dup:
                yield f'{where} · 같은 한국어 이름 중복 · “{dup[0]}” · 한 번만 자연스럽게 이어 쓰세요.'
    for s in d['sections']:
        for i,b in enumerate(s['blocks'],1):
            if b['type']!='derive':
                continue
            for j,step in enumerate(b['steps'],1):
                lhs=step.get('lhs','')
                rhs_items=step.get('rhs',[])
                rhs_txt=' '.join(r['tex'] if isinstance(r,dict) else str(r) for r in rhs_items) if isinstance(rhs_items,list) else str(rhs_items)
                if step.get('op','=')=='=' and re.search(r'=\s*(?:0|\\mathbf\{0\})\s*$',lhs) and '=' in rhs_txt:
                    yield f"{s['id']}#{i} {j}줄 · 방정식 등호 연쇄 오류 · {lhs} = {rhs_txt} · op를 \\implies로 바꾸거나 두 줄로 나누세요."
    # Stay within one row / one sentence. Do not match a nearby rounded input
    # solely because the preceding sentence uses an exact result.
    for where,words in stated_claims(d):
        for line in re.split(r'(?<=[.!?。])\s+|\n',words):
            mark=re.search(r'반올림\s*(?:전|없는|하지 않은)|참값|정확한 값',line)
            if not mark:
                continue
            if re.search(r'유한\s*소수|정의값|정의한 값|입력값 그대로|정확히 나누어|반올림이 필요 없',line):
                continue
            claim=line[mark.end():]
            found=re.search(r'\d+\.\d{3,}',claim)
            if not found or claim[found.end():].startswith(('…','..',r'\ldots',r'\dots')):
                continue
            if re.search(r'≈|≒|≃|\\(?:approx|simeq)|약\s*[$+\-−\d]|근삿값|근사|표시용',claim[:found.start()+1]):
                continue
            yield (f'{where} · 정확한 값과 표시값을 구분하세요 · {line[:110]}\n'
                   '  식이나 분수를 남기고 반올림한 수 바로 앞에 ≈ 또는 약을 붙입니다. '
                   '실제 유한소수면 그렇게 읽히도록 근거를 밝힙니다.')


def claim_review(d):
    """Return excerpts to falsify. A match never means a statement is false."""
    # Rank full clauses ahead of incidental wording in a worked operation.
    # Reserve a slot for each kind of check, even in a long derivation.
    picked={}
    for where,words in stated_claims(d):
        for s in re.split(r'(?<=[.!?。])\s+|\n',words):
            plain=re.sub(r'\$[^$]*\$','□',s).replace('**','')
            def choose(tag,rank,hint):
                weight=rank+2*bool(re.search(r'더는|않|못|불가|불가능|달라지면|바뀌면|없어|없습|실패|깨지|필요합',plain))
                weight-=2*bool(re.search(r'양변|우변|좌변|이항|통분|대입하면|부호가 바뀝',plain))
                weight+=min(2,len(re.findall(r'모든|전체|내내|반드시|항상|때만|어디서나',plain)))
                if plain.endswith('?'):
                    weight-=2
                picked.setdefault(tag,[]).append((weight,where,s.strip(),hint))
            # Evidence at one point must support the proposed behaviour nearby.
            # Keep this prompt distinct from a general change of assumptions.
            if re.search(r'한 (?:점|순간|시각|시점|지점|번)|이 순간|고립된|순간에|한곳|한 위치|단일 (?:관측|측정|표본)|가로질러|통과하|스치|닿으|접하',plain):
                local=bool(re.search(r'변화율|미분|기울기|방향|바뀌|뒤집|돌아|전환|부호|속도',plain))
                single=bool(re.search(r'고립된|한 (?:순간|시각|시점)|단일 (?:관측|측정|표본)|한 점에서만',plain))
                choose('국소',1+4*local+5*single,
                       '주어진 법칙을 지키며 같은 관측값을 내는 두 경우를 만든다. 한 점에 닿는 것과 그 점을 통과하는 것, 값과 기울기를 구별했나?')
            if re.search(r'바뀌면|바뀌었으므로|바뀐다면|달라지면|변하면|달라지므로|[으이하되나]면.{0,55}(?:바뀌|바뀝|변합|달라|뒤집|깨집|전환|통하지|성립하지|않습|실패|못합)|깨집니다|깨진다',plain):
                choose('조건',2 if re.search(r'깨|반대|뒤집|전환|달라져',plain) else 1,
                       '조건을 바꿔도 결론이 그대로인 경우가 있나? 이 예의 결론과 일반 규칙을 구별한다.')
            if re.search(r'(?:선형|곡선|주기적|단조|상수|일정하|대칭|매끄러|연속|불연속|양수|음수|볼록).{0,20}(?:이면|라면|이므로|이기에|여서|에서는|하므로|하면|일 때)',plain):
                choose('전달',3 if re.search(r'깨|실패|필요|반드시|됩니다|때문',plain) else 1,
                       '부분의 성질이 최종 결과에도 남는가? 중간에 상쇄되거나 입력과 무관한 경우를 시험한다. 보장이 없다는 말과 매번 실패한다는 말은 다르다.')
            if re.search(r'전체에서|경계까지|구간.{0,15}에서|구간 내|내내|양 끝에서|전 구간|이상일 때|이하일 때|내부에서|접합점',plain):
                choose('경계',3 if re.search(r'모든|항상|전부|내내|함께|이상일 때|이하일 때',plain) else 1,
                       '내부, 양 끝, 접합점을 나눠 본다. 양쪽에서 기울기와 고차 변화율까지 같은가?')
            if re.search(r'실패|발산|반복해야|정의되지|구할 수 없|풀 수 없|성립하지|도달하지|빗나|벗어납|불가능|보장되지',plain):
                choose('실패',3 if re.search(r'실패|발산|반복해야|빗나|불가능',plain) else 1,
                       '계산식이 정의되지 않나, 결론을 보장할 수 없나, 실제로 실패했나? 같은 조건에서 성공하는 예가 있나?')
            if re.search(r'항상|반드시|뿐입니다|에서만|때만|에만 |경우에만|무조건|언제나|어떤 .{0,20}도|해야 합니다|해야만|유일한|유일하게|보장합니다|하나라도|꼭 필요|빠지면|수밖에',plain):
                choose('단정',4 if re.search(r'하나라도|꼭 필요|빠지면|수밖에',plain)
                       else 2 if re.search(r'반드시|항상|무조건|뿐입니다|언제나|해야만|에만 ',plain) else 1,
                       '같은 조건에서 다른 결과가 나올 수 있나? 보장이 사라지는 것과 불가능해지는 것을 구별한다.')
    shown=set()
    for group in picked.values():
        for _,where,s,hint in sorted(group,key=lambda p:-p[0]):
            if s not in shown:
                shown.add(s)
                yield where,s,hint
                break


def first_read(d):
    """Show which explanations actually accompany the new reader's first use."""
    if not d['symbols']:
        return
    yield '기호를 처음 보는 곳 · 설명에서 용어 자체를 지워도 무엇을 하는 양인지 알 수 있나?'
    seen=set()
    for line in reading_path(d,main_only=True):
        for match in re.finditer(r'@([A-Za-z][A-Za-z0-9]*)',line):
            key=match[1]
            if key in seen or key not in d['symbols']:
                continue
            seen.add(key)
            # Limit feedback to local context. Keep @ids searchable in the JSON.
            excerpt=line[max(0,match.start()-22):match.end()+26].strip()
            yield f"  @{key} · {excerpt} → {d['symbols'][key][2]}"
    other=['@'+key for key in d['symbols'] if key not in seen]
    if other:
        yield '  기본 설명에 없는 기호 · '+', '.join(other)+' · 보충·보기용인가? 결론에 필요한 비교식이 거기에만 있지 않은가?'


def closest_passage(d,q):
    """Locate a passage to try copying. Similar language alone is not an error."""
    def chunks(s):
        # Korean word endings vary. Ignore equation numbers and math markup.
        words=re.findall(r'[가-힣]{2,}',re.sub(r'\$[^$]*\$',' ',s))
        return {w[i:i+2] for w in words for i in range(len(w)-1)}-{'니다','합니','습니','에서','으로','때문','입니'}
    # The answer or its explanation can repeat the key inference in a table
    # even when the prompt mostly describes a fresh setting.
    ix=q['correct']
    answer=chunks(q['options'][ix])
    explanation=chunks(q['feedback'][ix])
    want=answer|chunks(q['prompt'])
    best=None
    score=0
    for where,words in examples_in_lesson(d,split=True):
        for phrase in re.split(r'(?<=[.!?。])\s+|\n',words):
            got=chunks(phrase)
            def overlap(target):
                common=len(target & got)
                return common/(len(got)+len(target)) if common>=4 else 0
            similarity=max(overlap(want),overlap(answer),overlap(explanation))
            if similarity>score:
                score=similarity
                best=(where,phrase[:180])
    return best


def figure_evidence(figure):
    """Contrast the units and labels in the actual figure with the prose."""
    kind=figure['type']
    if kind=='table':
        yield '  '+' | '.join(figure['columns'])
        for row in figure['rows']:
            yield '  '+' | '.join(row)
        yield '  각 칸을 식으로 다시 읽는다. 같은 행이 같은 물리량을 비교하는가? 등호 양쪽의 단위와 스칼라·벡터 구분까지 일치하는가?'
    elif kind=='flow':
        for step in figure['stages']:
            yield '  '+step['name']+' → '+step['why']
    elif kind=='compare':
        yield '  '+' / '.join(item['name']+' '+format(item['value'],'.6g')+' '+figure['unit']
                              for item in figure['items'])
    elif kind=='image':
        yield '  '+figure['alt']
    elif kind=='experiment':
        for mode in figure['modes']:
            samples=mode['frames']
            ids={figure['start'],0,len(samples)-1,*(stop['index'] for stop in mode['stops'])}
            yield '  '+mode['name']+' · '+figure['control']+' · '+str(len(samples))+'곳'
            for j in sorted(ids):
                frame=samples[j]
                yield '    '+frame['value']+' → '+frame['alt']+' / '+frame['note']
                if frame.get('trace'):
                    for stop in figure['trace']['stops']:
                        row=frame['trace'][stop['index']]
                        yield '      '+stop['label']+' · '+row['value']+' / '+row['note']
    elif kind=='model':
        for panel in figure['panels']:
            yield '  '+panel['name']+' / '+panel['alt']
        probe=figure.get('probe',{})
        if probe.get('observations'):
            for i in sorted({probe['start'],0,len(probe['values'])-1}):
                yield '  '+str(probe['values'][i])+' → '+probe['observations'][i]
    elif kind=='plot':
        yield '  '+figure['xLabel']+' → '+figure['yLabel']
        if 'reference' in figure:
            yield '  기준선 '+str(figure['reference'])
        xs=figure['x']
        for i in sorted({figure.get('start',0),0,len(xs)-1}):
            row=[s['name']+' '+str(s['values'][i]) for s in figure['series'] if i<len(s['values'])]
            yield '  '+str(xs[i])+' → '+' / '.join(row)
        for series in figure['series']:
            if 'note' in series:
                yield '  '+series['name']+' · '+series['note']
        yield '  무엇을 고정하고 어떤 항을 합쳤나? 개별 항의 부호를 바꿔도 이름과 설명이 맞는지 본다.'


def explanation_load(block,where):
    """Only count default prose, never the equations being taught.

    Three consecutive reasons are an editing heuristic, not a phone height.
    The browser check measures actual lines and their neighbourhood separately.
    """
    window=[]
    for j,step in enumerate(block['steps'],1):
        text,n=re.subn(r'\$[^$]+\$','▢',step['why'])
        window=window[-2:]+[(j,n,text.replace('**',''))]
        if n>=4:
            yield f'{where} 전개 해설 {j}줄 · 식 {n}곳 · '+window[-1][2]
        elif len(window)==3 and all(k<4 for _,k,_ in window):
            total=sum(k for _,k,_ in window)
            if total>=8:
                yield (f'{where} 전개 해설 {j-2}–{j}줄 · 식 {total}곳 · '+
                       ' / '.join(reason for _,_,reason in window))


def first_pass(d):
    """Default prose includes the reasons next to the mathematics."""
    masked,n=re.subn(r'\$[^$]+\$','▢',d['intro'])
    if n>2:
        yield f"도입 · 식 {n}곳 · "+masked.replace('**','')
    for section in d['sections']:
        for i,b in enumerate(section['blocks'],1):
            if b['type']=='derive':
                yield from explanation_load(b,f"{section['id']}#{i}")
            if b['type']!='p':
                continue
            text=b['text']
            masked,n=re.subn(r'\$[^$]+\$','▢',text)
            if n>=5:
                yield f"{section['id']}#{i} · 식 {n}곳 · "+masked.replace('**','')


def repeated_columns(d):
    """Value agreement can be the lesson. Report it, never discard data."""
    def cell(text):
        text=re.sub(r'\s+|\$|\*\*','',text).replace('−','-')
        return re.sub(r'^(?:정확히|약|≈|\\approx)(?=[+-]?\d)','',text)
    for section in d['sections']:
        for i,b in enumerate(section['blocks'],1):
            if b['type']!='table' or len(b['rows'])<2:
                continue
            seen={}
            for label,column in zip(b['columns'],zip(*b['rows'])):
                values=tuple(map(cell,column))
                if len(set(values))<2 or not all(re.search(r'\d',x) for x in values):
                    continue
                if values in seen:
                    yield f"{section['id']}#{i} · ‘{seen[values]}’와 ‘{label}’의 숫자가 모든 행에서 같습니다."
                else:
                    seen[values]=label


def consequence_review(d):
    """Find an assumed implication, not just a word such as 'always'."""
    follow=[]
    for where,words in stated_claims(d):
        parts=re.split(r'(?<=[.!?。])\s+|\n',words)
        for i,s in enumerate(parts):
            plain=re.sub(r'\$[^$]*\$','□',s).replace('**','')
            if (i+1<len(parts) and re.search(r'보장|수도 있|단정|확실하지',plain)
                    and re.search(r'해야|반드시|무조건|언제나|항상|불가능|성립하지|사라집|실패',parts[i+1])):
                yield where+' · 보장 범위와 다음 단정 · '+s.strip()+' '+parts[i+1].strip()
                continue
            if (re.search(r'이면|라면|어지면|바뀌면|달라지면|이므로|때문에',plain)
                    and re.search(r'해야|반드시|따라|자동|휘어|굽어|깨집|불가능|성립하지|불가|뒤집|사라집|실패|보장합',plain)
                    and not plain.endswith('?')):
                follow.append(where+' · '+s.strip())
    yield from follow


def visible_sums(d):
    """Re-add the numbers a reader can see. Only plain signed literals.

    No general TeX evaluation, assumptions about units or rounding, or claim
    that the result in the prose must be the sum. Show both for comparison.
    """
    def rows(blocks):
        for b in blocks:
            if b['type']=='derive' and b.get('numericLabel'):
                for i,step in enumerate(b['steps'],1):
                    terms=[a.get('num',a['tex']).replace('−','-') for a in step['rhs']]
                    line=''.join(terms).replace(' ','')
                    if len(line)>128 or '.' not in line:
                        continue
                    if not re.fullmatch(r'[+-]?\d+(?:\.\d+)?(?:[+-]\d+(?:\.\d+)?)+',line):
                        continue
                    with localcontext() as ctx:
                        ctx.prec=len(line)+2
                        total=sum(map(Decimal,re.findall(r'[+-]?\d+(?:\.\d+)?',line)))
                    why=step.get('whyNum',step['why'])
                    yield f"{b['title']} {i}줄 · {line} = {total:f} · {why}"
            yield from rows(b.get('blocks',b.get('more',[])))
    for s in d['sections']:
        yield from rows(s['blocks'])


def chart_claims(d):
    """Challenge the opening against plotted data, including short series.
    Report sampled values, not extrema of the underlying continuous function.
    """
    chart=d['hero']
    xs=chart['x']
    yield '첫 관찰을 양 끝에서 다시 읽습니다 · '+d['intro']
    yield '  '+chart['xLabel']+' → '+chart['yLabel']+' · '+chart['caption']
    for s in chart['series']:
        ys=s['values']
        chosen={0,len(ys)-1,ys.index(min(ys)),ys.index(max(ys))}
        chosen.update(i for i in (chart.get('start',0),*chart.get('markers',[])[:3]) if i<len(ys))
        if 0 in xs[:len(ys)]:
            chosen.add(xs.index(0))
        yield '  '+s['name']+' · '+' / '.join(f'{xs[i]:.6g} → {ys[i]:.6g}' for i in sorted(chosen))
        if 0 in xs[:len(ys)]:
            zero=ys[xs.index(0)]
            for side,key in ((1,'양수'),(-1,'음수')):
                part=[(y-zero,i) for i,(x,y) in enumerate(zip(xs,ys)) if side*x>0]
                if not part:
                    continue
                lo,a=min(part)
                hi,b=max(part)
                eps=1e-12*max(map(abs,ys))
                if lo < -eps and hi > eps:
                    yield (f'  같은 {key} 쪽에서도 0일 때보다 {xs[a]:.6g}에서는 낮고 {xs[b]:.6g}에서는 높습니다. '
                           '부호만으로 결론을 내렸다면 비교한 구간이나 두 지점을 명시하세요.')
    yield '  이 점들은 표본입니다. 그 사이까지 일반화하려면 식으로 확인합니다. 크기와 방향, 합과 변화율을 구별합니다.'


def transition_checks(d):
    """Check what changes *on screen* when a derivation switches to values."""
    def compact(s):
        return re.sub(r'\\[,;!: ]|\s','',expanded_symbols(d,s)).replace('−','-')
    for section in d['sections']:
        for i,b in enumerate(section['blocks'],1):
            if not b.get('numericLabel'):
                continue
            prev=None
            for j,step in enumerate(b['steps'],1):
                left=compact(step.get('lhsNum',step['lhs']))
                op=step.get('opNum',step.get('op','='))
                right=compact(''.join(a.get('num',a['tex']) for a in step['rhs']))
                if (prev and prev[1:]==(op,right) and (not left or left==prev[0])
                        and step.get('whyNum',step['why']).strip()==step['why'].strip()):
                    yield (f"{section['id']}#{i} · 숫자 전환 {j-1}–{j}줄이 같습니다 · {right[:65]}\n"
                           '  앞줄에 아직 계산하지 않은 곱이나 괄호를 남기세요. '
                           '값이 같은 이유가 핵심이면 whyNum으로 그 이유를 알려 주세요.')
                prev=left,op,right


def body_tables(d):
    """Inspect all immediately visible tables, including a hero lookup."""
    hero=d.get('hero')
    if hero and hero['type']=='table':
        yield 'hero',hero,len(hero['rows'])*(len(hero['columns'])-1)
    for s in d['sections']:
        for i,b in enumerate(s['blocks'],1):
            if b['type']=='table':
                yield f"{s['id']}#{i}",b,len(b['rows'])*(len(b['columns'])-1)


def measurement_grids(d):
    """Distinguish a dense lookup from a short table of formulas or logic."""
    numeric=re.compile(r'(?:약|≈|\\approx)?([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+))(?:%|[a-zA-Z°Ωμ]+)?')
    for where,b,n in body_tables(d):
        if n<9 or b['title'] in d.get('review',{}).get('lookups',{}):
            continue
        samples=[]
        for row in b['rows']:
            for value in row[1:]:
                plain=re.sub(r'[$*\s]|\\,','',value).replace('−','-')
                plain=re.sub(r'(?<=\d)(?:,|\{,\})(?=\d{3}(?:\D|$))','',plain)
                match=numeric.fullmatch(plain)
                if match:
                    samples.append(match[1])
        if len(samples)>=9 and len(samples)*3>=n*2 and not set(samples)<={'0','1'}:
            yield (f"{where} · {b['title']} · 본문에서 비교할 수치 {len(samples)}칸\n"
                   '  위아래, 기울기, 가장 작은 위치 중 판단에 필요한 차이를 그림으로 보이고 표는 detail에 둡니다. '
                   '정확한 값을 직접 찾는 수업이면 review.lookups에 표 제목과 학생이 찾을 행·열을 적습니다.')


def short_explanations(d):
    """Read a short explanation as a learner sees it, without later context."""
    for key,entry in d['symbols'].items():
        yield '기호 @'+key,entry[0],' '.join(entry[2:])
    def visit(blocks,path):
        for i,b in enumerate(blocks,1):
            here=path+'#'+str(i)
            if 'term' in b:
                yield here,b['term'],b['aside']
            if b['type']=='equation':
                for part in b['parts']:
                    if 'note' in part:
                        yield here,part['tex'],part['note']
            for child in ('more','blocks'):
                if child in b:
                    yield from visit(b[child],here+'/'+child)
    for s in d['sections']:
        yield from visit(s['blocks'],s['id'])


def grouped_references(d):
    """Compare spatial shorthand with the preceding displayed equation.

    An annotated span can itself contain a sum. Show the actual spans in
    order, without assuming that one span means one mathematical term.
    """
    pointer=re.compile(r'(?:앞|뒤|처음|마지막|왼쪽|오른쪽)(?:의|쪽)?\s*(?:두|세|네|다섯|[2-9])\s*항')
    for section in d['sections']:
        eq=None
        for i,block in enumerate(section['blocks'],1):
            if block['type']=='detail':
                continue
            if eq and block['type']=='p':
                parts=eq['parts']
                names=[p.get('note','') for p in parts if not p.get('op')]
                if len(names)>=3 and any(p.get('op') and p['tex'] in ('+','−','-') for p in parts):
                    for sentence in re.split(r'(?<=[.?!])\s+',block['text']):
                        if pointer.search(sentence):
                            identified=bool(re.search(r'\$[^$]+\$',sentence)) or any(
                                name and name in sentence for name in names)
                            yield f"{section['id']}#{i}",eq,sentence,identified
            eq=block if block['type']=='equation' else None


def compact_review(d):
    opening=re.sub(r'\$[^$]+\$','▢',d['title']+' '+d['intro']).replace('**','')
    yield '첫 장면 · '+opening
    yield '  상태, 입력, 출력, 변수, 계수라는 말을 가려 봅니다. 무엇을 움직여 어떤 차이를 보는지 하나씩 짚을 수 있나요?'
    for where,eq,phrase,_ in grouped_references(d):
        yield f"{where} · 항의 순서 대조 · "+phrase
        yield '  '+' '.join(p['tex']+('〔'+p['note']+'〕' if 'note' in p else '') for p in eq['parts'])
        yield '  바꾸는 양에 표시하세요. 설명에서 빠진 항과 남는 항이 실제로 그 자리에 있나요?'
    tables=list(body_tables(d))
    if tables:
        yield '휴대폰 본문 표 · 행 이름을 뺀 칸 수 합계 '+str(sum(k for _,_,k in tables))
        for where,b,n in tables:
            if n>=8 or len(b['columns'])>=4:
                yield f"  {where} · {n}칸 · "+b['title']+' · '+' / '.join(b['columns'])
        if any(n>=8 for _,_,n in tables):
            yield '  그림과 전개를 읽은 뒤 새로 알게 되는 한 가지를 고릅니다. 결과를 다시 모은 표는 바로 그 자리에서 펼치게 합니다.'
    pairs=list(short_explanations(d))
    if pairs:
        yield '짧은 풀이 대조 · 왼쪽 항 전체에만 오른쪽 말을 적용합니다. 식의 다른 부분을 가리고 한 값을 대입하세요.'
        for where,term,text in pairs:
            if re.search(r'같|일치|만큼|부호|커지|작아|줄어|늘어|감속|가속|증가|감소|이면|일 때|비례|항상|끝에서|비율|일수록|변할 때',text):
                yield f'  {where} · {term} ↔ {text}'
        yield '  음수에서 더 작아질 때 크기도 작아지나요? 원래 양과 변화율, 식 전체와 항 하나를 다른 값으로 두고 풀이를 시험합니다.'
    for where,line in stated_claims(d):
        if re.search(r'한 (?:점|순간|시점)|한 번만|고립|통과|지나가|가로지|스치|전환 시|영점',line) and re.search(r'0|부호|전환|기울기|방향',line):
            yield '관측 하나로 정해지는가 · '+where+' · 같은 값에서 양옆의 방향이 다른 두 경우를 만듭니다. 표와 제목도 그 차이를 지키나요?'
            break


def focus_notes(d):
    yield from compact_review(d)
    for q in d.get('review',{}).get('questions',[]):
        yield '막힌 지점 · '+q['ask']+' → '+q['because']
    if d.get('review') and not d['review'].get('questions'):
        yield '유도 중간을 물었다면 review.questions에 질문별로 본문에서 그 연산이 생긴 이유를 인용합니다.'
    if d.get('hero',{}).get('type')=='plot':
        yield from chart_claims(d)
    if any('행렬식' in line for line in reading_path(d,main_only=True)):
        yield '두 뜻이 있는 이름 · 행렬식은 정사각행렬에서 구한 수입니다. 행렬이 들어간 등식이나 행렬 방정식과 구분했나요?'
    for section in d['sections']:
        for b in section['blocks']:
            for step in b.get('steps',[]):
                if re.search(r'(?:차원|치수|모양|크기).{0,15}(?:맞추|맞기|맞아)',step['why']):
                    yield '연산 이유 · '+step['why']+' · 크기가 같은 후보가 두 개라도 무엇으로 고르나요? 한 성분에 작용하는 규칙을 본문에 보입니다.'
    for where,line in raw_notation(d):
        yield f'평문 기호 확인 · {where} · {line}'
    for where,line in printed_precision(d):
        yield f'표시 정밀도 확인 · {where} · {line[:120]}'
    for i,f in enumerate(review_figures(d),1):
        if f['type']=='model' and len(f['panels'])>1:
            yield f"비교 그림 {i} · "+' / '.join(panel['name'] for panel in f['panels'])
            yield '  학생 설명 · '+f['caption']
            if d.get('review'):
                yield '  저자 기록 · '+d['review']['figures'][i-1]['setup']
            yield '  저자 기록을 가린다. 양쪽에 필요한 출발 조건과 관찰 범위가 모두 보이는가? 이전 예의 값으로 잘못 읽힐 구석을 고친다.'
    sums=list(visible_sums(d))
    if sums:
        yield '화면에 보이는 수만 더한 값과 해설을 대조한다. 반올림 순서에 따라 달라지면 표시 자릿수나 설명을 고친다.'
        yield from sums
    columns=list(repeated_columns(d))
    if columns:
        yield from columns
        yield '  일치가 관찰 목표인가? 그 외에는 한 열로 합치고 관계를 한 문장으로 읽는다. 자릿수 대조는 보충에 둔다.'
    cases=list(dict.fromkeys(consequence_review(d)))
    if cases:
        yield '조건을 바꿔도 결론이 같은 경우를 하나씩 시험할 문장'
        yield from ('  '+s for s in cases[:6])
        yield '  바꾼 부분이 결과에 전혀 영향을 주지 않아도 되는가? 중간값을 고정하거나 두 효과를 상쇄해 본다. 보장이 없다는 말이 다음 문장에서 반드시 실패한다는 말로 바뀌지 않는지도 살핀다.'


def crowded_path(d):
    """Put neighbouring paragraphs back together before recommending edits.

    A closed detail does not split a thought. An actual figure or worked
    calculation does. Keep this an advisory for the author, not a quota.
    """
    inline=r'\$[^$]+\$'
    hero=d.get('hero',{})
    if hero:
        intro=d['intro']
        caption=hero['caption']
        if len(re.findall(inline,intro+' '+caption))>=5:
            yield '첫 그림 앞뒤 · '+intro+' → '+caption
            yield '  앞에는 상황을, 뒤에는 눈으로 볼 차이 하나를 남긴다. 계산 조건이나 같은 수를 두 번 읽히지 않았나?'
    crowded=[]
    for section in d['sections']:
        window=[]
        best=None
        for i,block in enumerate(section['blocks'],1):
            if block['type']=='detail':
                continue
            if block['type']!='p':
                window=[]
                continue
            window=window[-2:]+[(i,block['text'])]
            text=' '.join(s for _,s in window)
            count=len(re.findall(inline,text))
            if count>=8 and (not best or best[0]<count):
                where=section['id']+'#'+str(window[0][0])
                if len(window)>1:
                    where+='–'+str(i)
                best=(count,where,text)
        if best:
            crowded.append(best)
    if crowded:
        yield '이어 읽을 때 식이 몰리는 곳 · 조작 없이 읽는 문단만 모았다.'
        for count,where,text in sorted(crowded,key=lambda row:-row[0])[:2]:
            yield f'  {where} · 식 {count}곳 · '+re.sub(inline,'▢',text).replace('**','')
        yield '  식을 가려도 무엇을 왜 바꾸는지 읽히나? 비어 버린 말에 물리적 뜻을 넣고, 같은 식은 한 번만 보여 준다.'


def review_path(d):
    """Place author checks next to what the reader will actually encounter."""
    r=d.get('review',{})
    yield '교정용 · 학생 화면에는 검산 기록을 싣지 않습니다.'
    yield d['title']+' / '+d['intro']
    yield from focus_notes(d)
    yield from crowded_path(d)
    for where,term,text in short_explanations(d):
        yield f'  설명 대상 {where} · {term} ↔ {text}'
    yield '결론을 보장하는 근거 · '+r.get('premise','어떤 조건에서, 왜 다른 해나 해석을 제외할 수 있나?')
    yield '성립하는 범위 · '+r.get('limit','가정 하나를 빼거나 극단을 넣으면 어느 줄이 바뀌나?')
    yield '처음 질문이 이미 결론을 단정하지 않는가? 그 질문에 맞는 답 한 문장을 본문에서 직접 찾는다.'
    if re.search(r'못|없|불가|정해|결정|고르|고를|선택|정할',d['title']):
        yield '  제목의 동사를 확인한다. 가능한 답이 여럿인가, 허용되는 답이 하나도 없나? 첫 그림의 설명도 같은 뜻인가?'
    if 'bridge' in r:
        claim,support=evidence_lines(d,r['bridge'])
        yield '  본문에서 읽는 결론 · '+claim
        yield '  근거가 되는 줄 · '+support
        yield '  조건 변경 · '+r['bridge']['test']
        yield '  조건을 바꿔도 같은 답이 나올 수 있나? 가정이 끝난 뒤까지 결론을 확장하지 않았나?'
    else:
        yield '  긴 유도라면 review.bridge에 기본 경로의 결론과 근거를 직접 인용하고 한 조건을 바꿔 대조하세요.'
    for where,excerpt in raw_notation(d):
        yield f'  일반 글자에 남은 수식 후보 · {where} · {excerpt}'
    for where,excerpt,hint in claim_review(d):
        yield f'  {where} · {excerpt}'
        yield '    '+hint
    precision=list(printed_precision(d))
    if precision:
        yield '표시한 자릿수로 다시 계산 · 정확히 맞는 값은 기호식으로 두고, 근삿값에는 ≈를 붙였나?'
        for where,line in precision:
            yield '  '+where+' · '+line
    yield from first_read(d)
    for i,figure in enumerate(review_figures(d)):
        test=r['figures'][i] if r else {}
        yield f"\n그림 {i+1} · {figure['title']}"
        if figure.get('probe'):
            probe=figure['probe']
            values=probe['values']
            yield f"  {probe['label']} · 처음 {values[probe['start']]} · 양끝 {values[0]}, {values[-1]}"
        yield from figure_evidence(figure)
        yield '  '+figure['caption']
        yield '  고정한 것과 바꾼 것 · '+test.get('setup','본문과 그림에서 제약·단위·기준이 같은가?')
        yield '  경계 대조 · '+test.get('edge','양끝·일치·부호 전환에서 실제 값과 그림을 대조했는가?')
    for i,q in enumerate(d['checks']):
        test=r['checks'][i] if r else {}
        yield f"\n문제 {i+1} · {q['prompt']}"
        yield '  새 판단 · '+test.get('change','앞의 예를 그대로 보고도 새로 판단할 것은?')
        yield '  유지한 조건 · '+test.get('retained','원래 법칙과 경계에서 그대로 남는 제약을 확인한다.')
        if re.search(r'동안|구간|시각|경계|종단|끝점|처음|초기|고정|접합|상수|일정|바꾸|그대로',q['prompt']):
            yield '    바뀌지 않은 양쪽 끝 조건과 보존량에 대입한다. 내부에서만 가능한 예를 전체의 해로 두지 않았나?'
        yield '  조건 대입 · '+test.get('feasible','주어진 값들이 원래 식과 범위를 동시에 만족하나? 시간에 따라 변하면 구간 전체를 확인한다.')
        yield '  정답 반박 · 문제의 가정을 모두 지키면서 중간 항 하나만 0이나 상수로 둘 수 있나? 정답 중 결론 앞의 이유까지 참인가?'
        nearby=closest_passage(d,q)
        if nearby:
            yield '  연결된 표현 후보 · '+nearby[0]+' · '+nearby[1]
            yield '  이 문장을 그대로 골라도 풀리나? 새 조건을 지우고도 풀리면 질문을 바꾸거나 회상으로 옮긴다.'
        for j,(option,fb) in enumerate(zip(q['options'],q['feedback'])):
            correct=j==q['correct']
            yield '  '+('정답' if correct else '오답')+' '+option+' → '+fb
            ask='조건을 모두 지키면서 이 보기가 틀릴 수 있나?' if correct else '이 실수를 하면 실제로 이 보기가 나오나?'
            yield '    '+(test['options'][j] if test else ask)
    yield '기록과 본문이 다르면 학생이 읽는 문장·그림·선택지부터 고칩니다. 기록의 형식은 수학적 타당성이나 설명의 충분성을 보증하지 않습니다.'


def examples_in_lesson(d,split=False):
    """Collect student-facing examples, including optional ones. Ignore data URLs."""
    sep='\n' if split else ' '
    def words(b):
        for field in ('title','text','caption','aside','alt','numericLabel'):
            if field in b:
                yield b[field]
        for row in b.get('rows',[]):
            yield ' '.join(row)
        for s in b.get('stages',[]):
            yield s['name']+' '+s['why']
        for s in b.get('steps',[]):
            yield s['why']
            if 'whyNum' in s:
                yield s['whyNum']
        for part in b.get('parts',[]):
            if 'note' in part:
                yield part['note']
        for series in b.get('series',[]):
            if 'note' in series:
                yield series['note']
        yield from b.get('probe',{}).get('observations',[])
        for panel in b.get('panels',[]):
            yield panel['alt']
    def visit(items,path):
        for i,b in enumerate(items,1):
            current=path+'#'+str(i)
            yield current,sep.join(words(b))
            for child in ('more','blocks'):
                if child in b:
                    yield from visit(b[child],current+'/'+child)
    yield '도입',d['intro']
    if 'hero' in d:
        yield '첫 그림',sep.join(words(d['hero']))
    for s in d['sections']:
        if split:
            yield s['id'],s['title']
        yield from visit(s['blocks'],s['id'])


def repeated_questions(d):
    """Locate likely reuse of a worked case. This is not a semantic test."""
    symbol=re.compile(r'@([A-Za-z][A-Za-z0-9]*)')
    def normal(s):
        s=symbol.sub(lambda m:d['symbols'].get(m[1],[m[0]])[0],s)
        s=re.sub(r'\\(?:left|right|mathbf|mathrm|operatorname)\b|\\[,;! ]','',s)
        return re.sub(r'[\s{}$]','',s).replace('−','-')
    def numbers(s):
        s=re.sub(r'\(\d+(?:\.\d+)+[-–]\d+[a-z]?\)|[_^]\{?\d+\}?','',s)
        return set(re.findall(r'\d+(?:\.\d+)?',s))-{'0','1'}
    examples=[(name,normal(sample),numbers(sample)) for name,sample in examples_in_lesson(d)]
    for i,q in enumerate(d['checks'],1):
        prompt=normal(q['prompt'])
        tests=set()
        for fragment in re.findall(r'\$([^$]+)\$',q['prompt']):
            f=normal(fragment)
            if not re.search(r'=|\\(?:to|approx)|→',f):
                continue
            rhs=re.split(r'=|\\(?:to|approx)|→',f,1)[1]
            digits=re.findall(r'(?<![_^])\d+(?:\.\d+)?',rhs)
            if len(digits)>1 or (digits and digits[0] not in ('0','1')):
                tests.add(f)
        givens=numbers(q['prompt'])
        for name,text,shown in examples:
            if (len(prompt)>14 and prompt in text) or (tests and givens<=shown and all(k in text for k in tests)):
                yield i,name
                break


def reading_notes(d):
    """Editing prompts, never acceptance criteria or a surrogate for comprehension."""
    hero=d.get('hero',{})
    blocks=[b for s in d['sections'] for b in s['blocks']]
    def inspect(items):
        for b in items:
            yield b
            yield from inspect(b.get('blocks',b.get('more',[])))
    all_blocks=list(inspect(blocks))
    if 'review' not in d and (sum(b['type']=='derive' for b in all_blocks)>=2
                              or any(b.get('probe') for b in [hero,*all_blocks])):
        yield '긴 전개·조절 그림이 있습니다. --review로 가정과 경계, 모든 보기를 대조하고 새 원고에는 review를 남기세요.'
    inline=r'\$[^$]+\$'
    def reading_size(s):
        return len(re.sub(inline,'식',s))
    if hero:
        labels=[d['title'],d['intro'],hero['title'],hero['caption']]
        labels.extend(s['name'] for s in hero.get('items',hero.get('series',[])))
        # Avoid counting LaTeX superscripts and units as separate data rows.
        text=re.sub(r'\$[^$]*\$',' ',' '.join(labels))
        if len(re.findall(r'\d+(?:[.,]\d+)*',text))>6 or len(hero['caption'])>100:
            yield '첫 장면의 숫자·설명이 많습니다. 판단을 바꾸는 차이만 남기고 정확한 값은 그림에서 펼치게 하세요.'
        if reading_size(d['intro'])>75 or len(re.findall(inline,d['intro']))>=3:
            yield '도입에 앞으로 할 일이 나열됐을 수 있습니다. 짧은 상황과 예상 한 가지를 주고 이후의 기호·식 번호는 필요한 줄에 붙이세요.'
        if any(len(s['name'])>18 for s in hero.get('series',hero.get('panels',[]))):
            yield '첫 그림 이름이 깁니다. 범례에는 쉬운 양의 이름만, 전개식과 출처는 해당 본문에 두세요.'
    dense, long_paragraphs = [], []
    for s in d['sections']:
        for i,b in enumerate(s['blocks'],1):
            if b['type']!='p':
                continue
            source=b['text'].replace('**','')
            count=len(re.findall(inline,source))
            size=reading_size(source)
            if count>=5:
                dense.append(f"{s['id']}#{i}({count}식)")
            if size>125:
                long_paragraphs.append(f"{s['id']}#{i}({size}자)")
    def locations(items):
        return f'{len(items)}개 · '+', '.join(items[:8])+(' 외' if len(items)>8 else '')
    if dense:
        yield '문단에 수식이 몰린 곳 '+locations(dense)+'. 같은 계산을 반복하는지 보세요. 설명에 필요한 기호와 이름은 같이 두세요.'
    if long_paragraphs:
        yield '긴 문단 '+locations(long_paragraphs)+' · 식은 한 글자로 셌습니다. 대상이나 조건이 바뀌는지 보세요. 하나의 이유라면 길이만 보고 자르지 마세요.'
    references=sum(len(re.findall(r'\d+\.\d+[-–]\d+',str(b.get('text','')))) for b in blocks)
    if references>5:
        yield '본문의 식 번호가 반복됩니다. 원문으로 돌아갈 기준 번호만 전개 제목에 두고 나머지는 source에 모으세요.'
    for b in [hero,*all_blocks]:
        if b.get('probe') and b.get('panels'):
            claim=' '.join([b['title'],*[s['name'] for s in b['panels']]])
            if re.search(r'[≠≈<>=≤≥≡∝]|같다|다르다|커진다|작아진다',claim):
                yield '조절하는 그림의 고정 제목에 관계가 있습니다. 경계·겹침·반전 상태에서도 참인지 보세요. 값에 따라 달라지면 중립적인 이름과 probe.observations를 쓰세요.'
                break
    claims=list(claim_review(d))
    if claims and 'review' not in d:
        yield '성립 범위를 다시 읽을 곳 · '+', '.join(dict.fromkeys(point for point,_,_ in claims))+' · --review에서 실제 문장과 반례 질문을 대조하세요.'
    places=[name for name,_ in printed_precision(d)]
    if places:
        yield ', '.join(places)+'에 정확성을 말하는 표현과 긴 소수가 함께 있습니다. --review에서 보이는 자릿수로 다시 대입해 보세요. 필요하면 수치 전환에 opNum을 쓰세요.'
    for name,excerpt in raw_notation(d):
        yield f'{name}의 일반 글자에 수식 기호가 남았습니다 · {excerpt} · 본문·why의 식은 $...$로, 일반 글자 전용 칸은 짧은 이름으로 씁니다.'
    if d['symbols'] and not any(b.get('term') for b in all_blocks):
        yield '처음 보는 용어 하나를 term과 aside로 짚어 볼 수 있는지 확인하세요.'
    if any(b['type']=='p' and len(re.findall(r'\d+(?:[.,]\d+)*',re.sub(r'\$[^$]*\$',' ',b['text'])))>7 for b in blocks):
        yield '한 문단에 숫자가 몰려 있습니다. 차이는 그림에 맡기고 값·비율·감소율의 반복은 덜어 보세요.'
    if not any(b.get('more') or (b['type']=='detail' and any(t['type']=='detail' or t.get('term') for t in b['blocks'])) for b in all_blocks):
        yield '어려운 대목에서 뜻 → 예시 또는 이유까지 따라갈 필요가 있는지 검토하세요.'
    heavy=('derive','plot','table','equation','flow','image','compare','model','experiment')
    if d.get('collection'):
        for section in d['sections']:
            if sum(b['type'] in heavy for b in section['blocks'])>5:
                yield section['id']+' · 이 글만 읽어도 식이나 도표가 많습니다. 한 질문에서 벗어나는 계산과 비교가 있는지 살펴보세요.'
    elif len(d['sections'])>4 or len(d['checks'])>2 or sum(b['type'] in heavy for b in blocks)>5:
        yield '짧은 주제라면 기본 경로가 깁니다. 곁가지 계산이나 대조표는 해당 문장 옆의 detail로 옮길 수 있습니다.'
    if len(d['checks'])>1 and len({q['correct'] for q in d['checks']})==1:
        yield '정답 위치가 반복됩니다. 순서가 단서가 되는지 검토하세요.'
    for index,where in repeated_questions(d):
        yield f'연습 {index}번의 조건이 {where}에도 있습니다. 접힌 보충까지 확인해 같은 답을 이미 보였다면, 판단이나 결과가 바뀌는 새 조건을 쓰세요.'
    def amounts(s):
        # Look only for repeated printed numbers, not powers and subscripts.
        return set(re.findall(r'(?<![\d_^])\d+(?:\.\d+)?',s))-{'0','1'}
    for s in d['sections']:
        for i,b in enumerate(s['blocks']):
            if b['type']!='table':
                continue
            rows=amounts(' '.join(' '.join(r) for r in b['rows']))
            after=s['blocks'][i+1:i+2]
            if any(len(rows & amounts(text))>=2 for text in [b.get('caption',''),*[p.get('text','') for p in after]]):
                yield f"{s['id']}#{i+1}의 표에서 읽은 수들이 근처에 다시 나옵니다. 해석만 남기거나, 계산 내역을 표와 함께 접을 수 있는지 보세요."


def reading_path(d,main_only=False):
    """Default narrative followed by a separate editorial answer and interaction audit."""
    def block(b):
        kind=b['type']
        if kind=='p':
            if 'subhead' in b:
                yield '  ─ '+b['subhead']
            yield b['text']
            return
        if kind=='detail':
            return
        yield '['+kind+'] '+b['title']
        if kind=='derive':
            for i,step in enumerate(b['steps'],1):
                rhs=' '.join(a['tex'] for a in step['rhs'])
                yield f"  {i}. {step['lhs']} {step.get('op','=')} {rhs}  — {step['why']}"
        elif kind=='equation':
            yield '  '+' '.join(a['tex'] for a in b['parts'])
            for a in b['parts']:
                if 'note' in a:
                    yield '  '+a['tex']+'  — '+a['note']
                    if 'explain' in a:
                        yield '    상세 · '+' → '.join(a['explain'])
        elif kind=='flow':
            for a in b['stages']:
                yield '  '+a['name']+'  — '+a['why']
        elif kind=='table':
            for row in [b['columns'],*b['rows']]:
                yield '  '+' | '.join(row)
        elif kind=='experiment':
            frame=b['modes'][0]['frames'][b['start']]
            yield '  '+frame['value']+' · '+frame['alt']+' · '+frame['note']
        elif kind in ('model','plot','compare'):
            objects=b[{'model':'panels','plot':'series','compare':'items'}[kind]]
            names=[a['name'] for a in objects]
            if kind=='plot':
                names.extend([b['xLabel'],b['yLabel']])
            yield '  '+' | '.join(names)
        if 'caption' in b:
            yield '  '+b['caption']

    def lines():
        if not main_only:
            yield '기본 경로 교정용 · 그림은 이름과 설명만 표시합니다. 화면에서 실제 관계도 읽어 보세요.'
        yield '\n# '+d['title']
        yield d['intro']
        if 'hero' in d:
            yield from block(d['hero'])
        for section in d['sections']:
            yield '\n## '+section['title']
            for b in section['blocks']:
                yield from block(b)
        if main_only:
            return
        yield '\n## 연습 질문'
        for q in d['checks']:
            yield q['prompt']
        yield '\n## 대조할 조건과 근거 · 부록'
        yield d['conditions']
        yield d['source']
        yield d['recall']
        if d.get('hero'):
            h=d['hero']
            yield '\n## 교정 전용 · 첫 그림에서 학생이 실제로 읽는 양'
            yield d['intro']+' / '+h['title']
            yield from figure_evidence(h)
            yield h['caption']
            yield '제목의 동사와 축의 양이 실제 연산과 맞는가? 어느 항을 포함하고 무엇을 고정했는가? 첫 그림에서만 푼 제약·바꾼 기준은 그림 앞에 밝혔는가?'
        def nested(items):
            for b in items:
                yield b
                yield from nested(b.get('blocks',b.get('more',[])))
        all_blocks=list(nested([d.get('hero',{}),*[item for s in d['sections'] for item in s['blocks']]]))
        for b in all_blocks:
            if b.get('type')=='transform':
                yield '교정 전용 · '+b['title']
                yield '  '+' = '.join(b['start'])
                for m in b['moves']:
                    if 'group' in m: yield '  구간 · '+m['group']
                    if 'base' in m: yield '  돌아갈 행 · '+str(m['base'])
                    if 'rule' in m: yield '  전제 · '+m['rule']
                    if 'given' in m: yield '  함께 쓰는 식 · '+' = '.join(m['given'])
                    yield '  '+m['title']+' · '+m['why']
                    for item in m.get('meanings',[]):
                        if isinstance(item,list):
                            yield '    $'+item[0]+'$ '+item[1]+' — '+item[2]
                    yield '  '+' = '.join(m['next'])
                    for path in m['paths']:
                        yield '    '+', '.join(path['from'])+' → '+(', '.join(path['to']) if 'to' in path else '소거 '+path['cancel'])
            if 'numericLabel' not in b:
                continue
            yield '\n## 교정 전용 · 수치 전환 '+b['numericLabel']
            for i,s in enumerate(b['steps'],1):
                rhs=' '.join(a.get('num',a['tex']) for a in s['rhs'])
                op=s.get('opNum',s.get('op','='))
                lhs=(s.get('lhsNum') or s['lhs']) if s['lhs'] else ''
                yield f"  {i}. {lhs} {op} {rhs}  — {s.get('whyNum',s['why'])}"
            yield '보이는 값으로 같은 계산을 하면 말한 오차 안에 드는가? 표시용 근삿값을 정확한 해라고 부르지 않았는가?'
        yield '\n## 교정 전용 · 선택지를 고른 뒤 보이는 설명'
        for i,q in enumerate(d['checks'],1):
            yield f"{i}. {q['prompt']}  [복습 {q['revisit']}]"
            for j,(option,response) in enumerate(zip(q['options'],q['feedback'])):
                tag='정답' if j==q['correct'] else '오답'
                yield f"  {tag} {option} → {response}"
        yield '오답 해설의 실수를 그대로 계산하면 그 오답이 나오는가? 개념형은 그 명제를 반박하는 구체적인 조건이 있는가?'
        for b in all_blocks:
            if 'probe' not in b:
                continue
            probe=b['probe']
            yield '\n## 교정 전용 · 조절 범위와 고정 문구'
            yield b['title']+' / '+b['caption']
            for pane in b['panels']:
                yield pane['name']+' / '+pane['alt']
            for j,v in enumerate(probe['values']):
                if 'observations' in probe or j in (0,len(probe['values'])-1,probe['start']) or v==0:
                    yield '  '+probe['label']+' '+str(v)+' '+(probe['observations'][j] if 'observations' in probe else '')
            yield '양 끝·기준값·일치점에서도 제목, 대체 설명과 캡션이 그림에 맞는가?'
    for line in lines():
        yield line if main_only else expanded_symbols(d,line)
