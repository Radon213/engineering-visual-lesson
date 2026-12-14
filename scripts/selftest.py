#!/usr/bin/env python3
"""Offline smoke and negative tests for an unpacked skill. No dependency installs."""
import json
from copy import deepcopy
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REF=ROOT/'references'
RENDER=ROOT/'scripts'/'render.py'


def run(folder, source, target, good=True, reason=None):
    r=subprocess.run([sys.executable,'-B',str(RENDER),str(source),str(target)], cwd=folder,
                     capture_output=True, encoding='utf8')
    if good != (r.returncode==0):
        raise RuntimeError(source.name+' unexpected result '+r.stdout+r.stderr)
    if not good and (target.exists() or 'Traceback' in r.stderr):
        raise RuntimeError(source.name+' 오류 원고를 출력했거나 예외 처리가 누락됨')
    if reason and reason not in r.stderr+r.stdout:
        raise RuntimeError(source.name+' 예상과 다른 진단 '+r.stdout+r.stderr)


def connection_checks(work):
    """Use a non-control problem to break one visible correspondence at a time."""
    path=work/'두 층의 벽.json'
    subprocess.check_call([sys.executable,'-B',REF/'connected-example.py',path],cwd=work)
    if path.read_bytes()!=(REF/'coupled.json').read_bytes():
        raise ValueError('연결 문단의 예제와 생성 원고가 다릅니다.')
    draft=json.loads(path.read_text(encoding='utf8'))
    path.with_suffix('.motion.json').write_bytes((REF/'coupled.motion.json').read_bytes())
    run(work,path,work/'연결 검사.html')
    for flag in ('--check','--links','--prose','--visual','--focus','--review','--proof'):
        r=subprocess.run([sys.executable,'-B',RENDER,path,flag],text=True,capture_output=True,cwd=work)
        if r.returncode:
            raise ValueError('열전달 예제 '+flag+' '+r.stdout+r.stderr)
        if flag=='--links' and '일반 문단의 지시 표현 후보' not in r.stdout:
            raise ValueError('설명 사이에 끼어 있는 일반 문단도 대조하세요.')
    from connections import reread
    sample=[dict(type='p',text='목표는 오른쪽에 있습니다.'),
            dict(type='p',text='이 수식은 어디에서 나왔을까요?'),
            dict(type='equation'), dict(type='p',text='오른쪽 괄호를 풉니다.'),
            dict(type='p',text='마지막 항을 보세요.'),
            dict(type='p',text='이 항을 확인합니다.',links={'example':'이 항'})]
    excerpts=list(reread({'sections':[dict(id='demo',blocks=sample)]}))
    if len(excerpts)!=3 or '앞 자료 없음' not in excerpts[0] or 'equation #3' not in excerpts[1]:
        raise ValueError('일반 문단의 검토 위치가 잘못되었습니다.')
    def first(b):
        return b[3]['modes'][0]['frames'][0]
    def target(b,key):
        return next(m for m in first(b)['marks'] if m[1]==key)
    # No match can be satisfied solely by the legend or a valid default.
    tests=[
        ('인용 없음',lambda b:b[2].update(text='두께가 같아도 온도 차는 다를 수 있습니다.'),'같은 이름과 식'),
        ('기호 뒤섞기',lambda b:b[2].update(text=b[2]['text'].replace('D_L','D_R')),'같은 이름과 식'),
        ('인용 반복',lambda b:b[2].update(text=b[2]['text']*2),'같은 이름과 식'),
        ('다른 문단 삽입',lambda b:b.insert(3,deepcopy(b[6])),'바로 뒤'),
        ('대상 없는 연결',lambda b:b[2].update(links={}),'관찰할 항'),
        ('겹친 이름',lambda b:b[4]['parts'][4].update(note='왼쪽 온도 차'),'정확히 하나'),
        ('두 항 같은 색',lambda b:b[4]['parts'][4].update(tone='blue'),'고유한'),
        ('첫 조건에서만 도형 없음',lambda b:first(b)['marks'].remove(target(b,'left')),'짚을 수 없습니다'),
        ('한 조건의 설명 훼손',lambda b:target(b,'left-label').__setitem__(4,'오른쪽 온도 차'),'왼쪽 온도 차'),
        ('표식 강조 어긋남',lambda b:target(b,'right').__setitem__(6,'blue'),'강조가 어긋'),
        ('말풍선만 표시',lambda b:b[4]['parts'][0].pop('explain'),'각 항 밑'),
        ('끝 식 부호 바꿈',lambda b:b[13]['moves'][-1]['next'].__setitem__(0,'-'+b[13]['moves'][-1]['next'][0]),'마지막 변환 결과'),
        ('풀이 생략',lambda b:b[13]['moves'][0].pop('meanings'),'항의 뜻'),
        ('조건 다름',lambda b:b[11].update(control='왼쪽 열전도율'),'두 그림 이상'),
        ('다른 초기 조건',lambda b:b[11].update(start=0),'두 그림 이상'),
        ('연동 상대 없음',lambda b:b[10].pop('sync'),'두 그림 이상'),
        ('잘못된 표식 이름',lambda b:b[2]['links'].update({'id-label':'경계 온도'}),'표식 이름'),
        ('누락된 식',lambda b:b.pop(4),'바로 뒤')]
    # Old button-only manuscripts must still report errors in pairs of named
    # examples. Test them separately so the continuous data doesn't mask a
    # missing label or an unmatched target in the first example.
    legacy=deepcopy(draft)
    for b in legacy['sections'][0]['blocks']:
        if b.pop('sweep',None):
            for frame in b['modes'][0]['frames']:
                frame['marks']=[m for m in frame['marks'] if m[0]!='prop']
    old=work/'이산 조건.json'
    old.write_text(json.dumps(legacy),encoding='utf8')
    old.with_suffix('.motion.json').write_bytes((REF/'coupled.motion.json').read_bytes())
    run(work,old,work/'이산 조건.html')
    def axis(b):
        return b[3]['sweep']
    scrub=[
        ('경계 누락',lambda b:axis(b)['at'].__setitem__(0,1),'대표 지점'),
        ('좌표 바꿈',lambda b:axis(b)['rows'][0].__setitem__(1,41),'대표 그림'),
        ('문구 누락',lambda b:axis(b).update(between=[]),'경계 사이의 설명 수'),
        ('서로 다른 단위',lambda b:axis(b)['display'].__setitem__(3,'초'),'두 그림 이상'),
        ('한 그림만 연속',lambda b:b[11].pop('sweep'),'두 그림 이상'),
        ('필드 중복',lambda b:axis(b)['fields'].append(axis(b)['fields'][0]),'좌표 번호'),
        ('행 순서 바꿈',lambda b:axis(b)['rows'].reverse(),'좌표별 표본'),
        ('표식 종류 변경',lambda b:axis(b)['fields'].__setitem__(0,[0,0]),'움직일 수 없는 필드'),
        ('그림 밖 조작',lambda b:b[11]['sweep'].update(grab=[140,358,40,90]),'범위와 폭'),
        ('조작 대상 누락',lambda b:axis(b)['grab'].update(mark='absent'),'물체는 하나'),
        ('정지한 축',lambda b:axis(b)['grab'].update(axis='x',band=[40,80]),'선택한 축'),
        ('두 손가락 폭',lambda b:axis(b)['grab'].update(band=[1,300]),'대상을 잡을 폭')]
    changed=work/'훼손.json'
    for index,(name,mutate,reason) in enumerate(tests+scrub):
        doc=deepcopy(legacy if index<len(tests) else draft)
        mutate(doc['sections'][0]['blocks'])
        changed.write_text(json.dumps(doc),encoding='utf8')
        try:
            run(work,changed,work/'잘못된 연결.html',False,reason)
        except RuntimeError as e:
            raise RuntimeError(name+' · '+str(e)) from e
    print('연결 원고 · 이산 조건과 연속 조절 · 독립 생성과 손상 사례',len(tests)+len(scrub),'건 통과')



def experiment_checks(work):
    """Check the portable example and invisible author decisions offline."""
    sample=work/'비교.json'
    subprocess.check_call([sys.executable,'-B',REF/'experiment-example.py',sample],cwd=work)
    draft=json.loads(sample.read_text(encoding='utf8'))
    output=work/'비교.html'
    run(work,sample,output)
    if draft['review']['figures'][0]['design']['belief'] in output.read_text(encoding='utf8'):
        raise ValueError('학생 파일에 저자 가설이 포함됐습니다.')
    def inspect(obj,good=True):
        sample.write_text(json.dumps(obj),encoding='utf8')
        r=subprocess.run([sys.executable,'-B',RENDER,sample,'--visual'],text=True,capture_output=True,cwd=work)
        if (r.returncode==0)!=good or 'Traceback' in r.stderr:
            raise ValueError('그림 선택 검사 '+r.stderr)
    inspect(draft)
    old=deepcopy(draft)
    old['review']['figures'][0].pop('design')
    inspect(old,False)
    run(work,sample,work/'기존 원고.html')  # old author notes remain compatible
    text=deepcopy(draft)
    text.pop('hero')
    text['review']['figures']=[]
    inspect(text,False)
    text['review']['omitted']=[dict(section='together',candidate='합의 막대 하나',
          reason='두 봉우리가 달라지는 시각을 보여 주지 못한다.',evidence='두 파형이 동시에 꼭대기에')]
    inspect(text)
    text['review']['omitted'][0]['evidence']='접힌 보충에만 있는 말'
    inspect(text,False)
    def reject(edit,diagnostic):
        source=deepcopy(draft)
        fig=source['hero']
        group=fig['modes'][0]
        edit(fig,group,group['frames'][0],source['review']['figures'][0]['design'])
        sample.write_text(json.dumps(source),encoding='utf8')
        run(work,sample,work/'만들면 안 되는 그림.html',False,diagnostic)
    reject(lambda b,m,f,d:d.update(fixed=d['belief']),'구분하세요')
    reject(lambda b,m,f,d:b.update(drag=[0,0,0,40]),'조절할 영역')
    reject(lambda b,m,f,d:b.update(start=-1),'첫 상태 번호')
    reject(lambda b,m,f,d:b['modes'].append(dict(m,name='둘',frames=m['frames'][:-1])),'조절축')
    reject(lambda b,m,f,d:m['stops'][1].update(index=0),'서로 다른 비교')
    reject(lambda b,m,f,d:m.update(frames=[f]*49),'도형과 그 이유')
    reject(lambda b,m,f,d:f['marks'].append(['point','sample0',1,1,'ink',1,'dot']),'이름 중복')
    reject(lambda b,m,f,d:f['marks'].append(['line','',-1,1,1,1,'ink',1,False]),'좌표 범위')
    reject(lambda b,m,f,d:f['marks'].append(['label','',100,100,'글자','ink','end',9]),'글자 크기')
    reject(lambda b,m,f,d:f['marks'].append(['line','',3,3,4,5,'url(#x)',1,False]),'표식 색')
    reject(lambda b,m,f,d:f['marks'].append(['script','',0]),'알 수 없는 도형')
    reject(lambda b,m,f,d:f.update(alt=f['value']),'대체 설명')
    from scene import Drawing, trace
    trial=draft['hero']
    trial['trace']=trace('표본 이동','관찰점',0,[('처음',0),('끝',1)],band=(22,98))
    for f in trial['modes'][0]['frames']:
        f['trace']=[]
        for x in (24,260):
            overlay=Drawing()
            overlay.dot(x,170,name='cursor')
            f['trace'].append(overlay.instant(x,str(x),'관찰점을 가로축에 맞춘다.'))
    inspect(draft)
    run(work,sample,work/'추적.html')
    reject(lambda b,m,f,d:f['trace'][1].update(x=24),'왼쪽부터 증가')
    reject(lambda b,m,f,d:f.update(trace=f['trace'][:1]),'추적축 눈금')
    reject(lambda b,m,f,d:b['trace'].update(areas=['sample0']),'다각형')
    reject(lambda b,m,f,d:b['trace'].update(hide=['nonexistent']),'대상 이름')
    reject(lambda b,m,f,d:b['trace'].update(hide=['flow'],areas=['flow']),'숨길 수')
    reject(lambda b,m,f,d:b['trace'].update(band=[98,22]),'추적 높이')
    reject(lambda b,m,f,d:f['trace'][0].update(onclick='unallowed'),'추적 순간')
    reject(lambda b,m,f,d:m['frames'][b['start']].update(trace=[]),'첫 조건에 추적')
    print('시각 실험 · 일반 수업, 저자 기록, 생략 이유와 잘못된 그림 거부 통과')


def motion_checks(work):
    # This test intentionally uses just the Python standard library.
    trial=work/'다른 원고.json'
    for ext in ['.json','.motion.json','.choreography.json']:
        trial.with_suffix(ext).write_bytes((REF/('charging'+ext)).read_bytes())
    target=work/'벡터.html'
    run(work,trial,target,reason='Manim')
    if '"_motion":' not in target.read_text(encoding='utf8'):
        raise RuntimeError('벡터가 HTML에서 누락됐습니다.')
    vectors=trial.with_suffix('.motion.json')
    original=json.loads(vectors.read_text(encoding='utf8'))
    def reject(edit,reason):
        doc=deepcopy(original)
        edit(doc)
        vectors.write_text(json.dumps(doc),encoding='utf8')
        run(work,trial,work/'잘못된 벡터.html',False,reason)
    def line(data):
        return data['groups'][0][0]['beats'][0]['tracks'][0]
    reject(lambda s:s['groups'][0].pop(),'단계 수 불일치')
    reject(lambda s:s['shapes'].append('<path/>'),'윤곽선')
    reject(lambda s:line(s)[3].pop(),'좌표·시간·색')
    reject(lambda s:line(s).__setitem__(2,-1),'좌표·시간·색')
    reject(lambda s:line(s)[3].__setitem__(4,1001),'좌표·시간·색')
    reject(lambda s:line(s).__setitem__(1,len(s['shapes'])),'좌표·시간·색')
    vectors.write_bytes((REF/'charging.motion.json').read_bytes())
    plan=trial.with_suffix('.choreography.json')
    modified=json.loads(plan.read_text(encoding='utf8'))
    modified['atoms']['rate']='y'
    plan.write_text(json.dumps(modified),encoding='utf8')
    run(work,trial,work/'미갱신.html',False,'원고 또는 연출')
    plan.write_bytes((REF/'charging.choreography.json').read_bytes())
    text=json.loads(trial.read_text(encoding='utf8'))
    text['sections'][2]['blocks'][1]['blocks'][1]['title']+=' (수정)'
    trial.write_text(json.dumps(text),encoding='utf8')
    run(work,trial,work/'미갱신.html',False,'원고 또는 연출')
    plain=work/'대조.html'
    subprocess.run([sys.executable,'-B',str(RENDER),str(trial),str(plain),'--plain'],
                   cwd=work,check=True,capture_output=True)
    if '"_motion":' in plain.read_text(encoding='utf8'):
        raise RuntimeError('--plain에 이전 벡터가 남아 있습니다.')


def prose_checks(work):
    """Only the same scene's own uncollapsed prose may support an argument."""
    sample=REF/'prose-example.json'
    source=json.loads(sample.read_text(encoding='utf8'))
    first=source['review']['prose'][0]
    src=work/'한글 문단.json'

    def report(path,mode='--prose',ok=True):
        p=subprocess.run([sys.executable,'-B',str(RENDER),str(path),mode],
                         cwd=work,capture_output=True,encoding='utf8')
        if ok != (p.returncode==0) or 'Traceback' in p.stderr:
            raise RuntimeError('문단 검사 실행 오류 '+p.stdout+p.stderr)
        return p.stdout+p.stderr

    text=report(sample)
    for label in ('〔이유를 가림〕','남은 비율 ▢는','이유 #8',first['why'],'인용 대조 2곳'):
        if label not in text:
            raise RuntimeError('문단 가리기와 복원 오류 '+label)
    if 'v2 전용' not in report(REF/'rc-example.json',ok=False):
        raise RuntimeError('이전 버전의 --prose 처리 오류')
    probe=deepcopy(source)
    probe['sections'][0]['blocks'].append(dict(type='p',text=(
        '비용 **차이**은 작습니다. 질량는 같습니다. 잔차이 작습니다. 행렬를 곱합니다. '
        '속도과 거리를 잽니다. 모은 값은 걷는 동안 그대로입니다. 온도가 높이 솟습니다. '
        '수식 안의 $\\text{차이은}$ 표기는 읽지 않습니다.')))
    src.write_text(json.dumps(probe),encoding='utf8')
    suggestions=[line for line in report(src).splitlines() if '조사 후보' in line]
    if len(suggestions)!=5 or any('조사 후보 '+v+' ·' not in line for line,v in
            zip(suggestions,('차이는','질량은','잔차가','행렬을','속도와'))):
        raise RuntimeError('조사 후보 대조 실패 '+repr(suggestions))
    # Removing an optional audit must not change any byte in the reader.
    clean=deepcopy(source)
    del clean['review']['prose']
    src.write_text(json.dumps(clean),encoding='utf8')
    if 'review.prose' not in report(src,ok=False):
        raise RuntimeError('미기록 원고를 --prose에서 통과시켰습니다.')
    run(work,src,work/'읽기.html')
    if (work/'읽기.html').read_bytes()!=(work/'prose-example.html').read_bytes():
        raise RuntimeError('교정 메모가 학생 화면에 남았습니다.')

    def reject(draft,reason='review.prose'):
        src.write_text(json.dumps(draft),encoding='utf8')
        run(work,src,work/'거부.html',False,reason)

    partial=deepcopy(source)
    partial['review']['prose'].pop()
    src.write_text(json.dumps(partial),encoding='utf8')
    if '빠진 글' not in report(src,ok=False):
        raise RuntimeError('독립된 글의 누락을 발견하지 못했습니다.')
    for item in (
            dict(section='missing'),dict(entry=first['limit'],limit=first['entry'],why='물을 담은 잔을'),
            dict(why=first['entry']),dict(why='다른 문장입니다.'),dict(why='남은 비율 $e^{-k'),
            dict(why=source['review']['prose'][1]['why']),dict(why='$e^{-kt}$'),
            dict(why='식탁에 두고 나왔습니다.'),dict(limit='고르게 섞이고',misread='고르게 섞이고'),
            dict(why=source['checks'][0]['prompt']),dict(ask='아'),dict(misread=first['ask']),
            dict(why='가린 이유입니다.'),dict(why='수식안문구'),dict(limit='같은 온도입니다.')):
        test=deepcopy(source)
        p=test['sections'][0]['blocks']
        p.append({'type':'detail','title':'접힌 검산','blocks':[{'type':'p','text':'가린 이유입니다.'}]})
        p.append({'type':'p','text':r'앞에서 같은 온도입니다. 기호는 $\text{수식안문구}$입니다.'})
        test['review']['prose'][0].update(item)
        reject(test)
    doubled=deepcopy(source)
    doubled['review']['prose'].append(first)
    reject(doubled)
    # A heading may guide a second reading, never stand in for a premise.
    heading=deepcopy(source)
    marker='처음 차이의 부호를 결정하는 기준'
    heading['sections'][0]['blocks'][4]['subhead']=marker
    src.write_text(json.dumps(heading),encoding='utf8')
    if marker not in report(src,'--proof') or marker in report(src):
        raise RuntimeError('소제목 교정 경로 분리 실패')
    heading['review']['prose'][0]['why']=marker
    reject(heading)
    heading['sections'][0]['blocks'][4]['subhead']='$x$'
    reject(heading,'subhead')
    # Test the cause of a diagnostic. A verbal paragraph cannot have zero crowded equations.
    long=deepcopy(source)
    long['sections'][0]['blocks'][0]['text']+=' 다음에도 온도를 잽니다.'*13
    src.write_text(json.dumps(long),encoding='utf8')
    notes=report(src,'--check')
    if '긴 문단' not in notes or '0식' in notes:
        raise RuntimeError('장문을 수식 밀집으로 잘못 분류했습니다.')
    print('초독 교정 · 본문 인용, 가리기, 누락·위장 방지, 저자 기록 분리 통과')



def release_checks(work):
    """Exercise the public CLI in isolation, including drafts that still need to build."""
    import math
    import re

    def fixture(name):
        return json.loads((REF/(name+'.json')).read_text(encoding='utf8'))

    source=work/'과목 적용.json'
    output=source.with_suffix('.html')
    marker=b'preserve the author output'
    output.write_bytes(marker)
    failed=[]
    def probe(data,reason=None,mode='--audit'):
        before=json.dumps(data,ensure_ascii=False).encode('utf8')
        source.write_bytes(before)
        r=subprocess.run([sys.executable,'-B',RENDER,source,mode],cwd=work,
                         capture_output=True,encoding='utf8')
        if source.read_bytes()!=before or output.read_bytes()!=marker:
            raise RuntimeError(mode+' 원고 또는 기존 HTML 변경')
        if (reason is None)!=(r.returncode==0) or 'Traceback' in r.stderr or (reason and reason not in r.stderr+r.stdout):
            raise RuntimeError(f'{mode} 기대 진단 {reason} / {r.stdout} {r.stderr}')
        if reason:
            failed.append(reason)
        return r.stdout

    def block(data,kind):
        def visit(items):
            for b in items:
                if b['type']==kind:
                    yield b
                yield from visit(b.get('blocks',b.get('more',[])))
        return next(visit(b for s in data['sections'] for b in s['blocks']))

    base=fixture('charging')
    for key in ('retained','feasible'):
        d=deepcopy(base)
        del d['review']['checks'][0][key]
        probe(d,key)
    d=deepcopy(base)
    d['review']['checks'][0]['options'].pop()
    probe(d,'정답과 오답')
    d=deepcopy(base)
    del block(d,'equation')['parts'][0]['explain']
    probe(d,'explain')
    d=deepcopy(base)
    del block(d,'transform')['moves'][0]['meanings']
    probe(d,'meanings')
    d=deepcopy(base)
    del d['review']['prose']
    probe(d,'prose')
    d=deepcopy(base)
    del d['review']['figures'][0]['design']
    probe(d,'design')
    d=deepcopy(base)
    del d['review']
    probe(d,'review')
    probe(d,mode='--check')
    run(work,source,work/'기록 없는 초고.html')
    if '비대상' not in probe(fixture('quality')):
        raise RuntimeError('검사 비대상 안내 누락')

    # Same magnitudes with opposite signs used to pass an implicit 1e-6 absolute tolerance.
    d=fixture('sensor')
    d['verify']=[dict(expr='-2e-9',expected=2e-9)]
    probe(d,'verify 0 계산값')
    d['verify']=[dict(expr='1e12+10',expected=1e12)]
    probe(d,'허용차')
    d['verify']=[dict(expr='0.1+0.2-0.3',expected=0)]
    probe(d,'atol')
    for bad in ['log1p(-1)','1/0','atan2(0,0)','sqrt(-1)','1e308*100']:
        d['verify']=[dict(expr=bad,expected=0)]
        probe(d,'verify 0 계산식')
    d['verify']=[dict(expr='1e12+10',expected=1e12,rtol=1e-10),
                 dict(expr='0.1+0.2-0.3',expected=0,atol=1e-15),
                 dict(expr='1/3',expected=.333,atol=.0005),
                 dict(expr='expm1(1e-18)',expected=1e-18),
                 dict(expr='log1p(1e-18)',expected=1e-18),
                 dict(expr='atan2(1,-1)',expected=math.pi*3/4),
                 dict(expr='hypot(3e200,4e200)',expected=5e200,rtol=1e-14)]
    probe(d)
    d['verify'][0]['rtol']=-1
    probe(d,'rtol')
    d['verify'][0].update(expected=1e308,rtol=1e300)
    probe(d,'허용차')
    d=fixture('sensor')
    s=d['hero']['series'][0]
    s.update(values=[1e-9,2e-9,0,3e-9],expect=[[0,-1e-9],[2,0]])
    probe(d,'x=1000')
    s['expect']=[[0,1.001e-9,0,.002],[2,1e-18,2e-18]]
    probe(d,mode='--check')
    s['expect'][0][2]=True
    probe(d,'atol')
    d=fixture('sensor')
    d['hero']['x']=[10**17+i for i in range(4)]
    probe(d,'오름차순')
    d=fixture('quality')
    d['hero']=deepcopy(block(d,'table'))
    probe(d,'review.lookups')
    d['review']['lookups']={d['hero']['title']:'합계 행에서 경고 열과 전체 열을 찾습니다.'}
    probe(d)
    d['hero']['layout']='not-a-layout'
    probe(d,'layout')
    d=deepcopy(base)
    d['intro']=d['intro']+' 종료 시각 t_f까지 확인합니다.'
    probe(d,'그대로 노출')
    d=deepcopy(base)
    d['sections'][0]['blocks'][0]['text']+=' 잔차 함수 잔차 함수를 봅니다.'
    probe(d,'중복')
    d=fixture('wall')
    d['sections'][0]['blocks'].append({'type':'derive','title':'등호 연쇄 시험','steps':[
        {'lhs':r'J','rhs':[{'id':'a','tex':r'k+4/k','tone':'ink'}],'why':'비용 식에서 출발합니다.'},
        {'lhs':r'\frac{dJ}{dk}=0','rhs':[{'id':'b','from':['a'],'tex':r'k^*=2','tone':'ink'}],'why':'극값에서 0으로 둡니다.'}
    ]})
    probe(d,'등호 연쇄')
    for generator in ['lever-example','connected-example','experiment-example']:
        r=subprocess.run([sys.executable,'-B',REF/(generator+'.py'),source],
                         cwd=work,capture_output=True,encoding='utf8')
        if not r.returncode or json.loads(source.read_text(encoding='utf8'))!=d or 'Traceback' in r.stderr:
            raise RuntimeError(generator+' 기존 원고 보호 실패')
    # Inspect the embedded data, not a string in the bundled JavaScript.
    run(work,REF/'sensor.json',output)
    payload=json.loads(re.search('id="lesson-data">(.*?)</script>',output.read_text(encoding='utf8'))[1])
    if {'verify','constants','review'} & payload.keys() or payload['hero']!=fixture('sensor')['hero']:
        raise RuntimeError('저자 기록이 노출되거나 계측 표본이 달라졌습니다.')
    print('출고 검사 · 기록·수치·계측·표·초고·덮어쓰기 방지 · 잘못된 입력',len(failed),'건 거부 통과')



def diagnostic_checks(work):
    """Verify KST adaptive diagnostic validation, downward drill, rejections, and HTML build."""
    diag_script = RENDER.with_name('diagnostic.py')
    example = REF / 'diagnostic.example.json'
    subprocess.run([sys.executable, '-B', str(diag_script), str(example), '--check'], check=True, cwd=work)
    html1 = work / '진단 1.html'
    html2 = work / '진단 2.html'
    subprocess.run([sys.executable, '-B', str(RENDER), str(example), '--diagnostic', str(html1)], check=True, cwd=work)
    subprocess.run([sys.executable, '-B', str(RENDER), str(example), '--diagnostic', str(html2)], check=True, cwd=work)
    if html1.read_bytes() != html2.read_bytes():
        raise RuntimeError('진단 HTML 비결정적 출력')
    # Step CLI downward-drill check
    sess = work / 'diag-session.json'
    out1 = json.loads(subprocess.check_output(
        [sys.executable, '-B', str(diag_script), str(example), '--step', str(sess)], cwd=work, encoding='utf8'))
    if out1['done'] or out1['question']['reason'] != 'start':
        raise RuntimeError('진단 시작 문항 오류')
    first_id = out1['question']['node']['id']
    out2 = json.loads(subprocess.check_output(
        [sys.executable, '-B', str(diag_script), str(example), '--step', str(sess), '--answer', 'dk',
         '--note', '개념 자체를 전혀 모르겠음', '--overall-note', '용어부터 설명해 주세요'], cwd=work, encoding='utf8'))
    if out2['done'] or out2['question']['reason'] != 'drill' or out2['question']['drillFrom'] != first_id:
        raise RuntimeError('모름 응답 뒤 하향 선수 드릴 실패')
    # Drive to completion with v2 CBM (unsure correct, wrong sure, short answer, dk)
    cur = out2
    unsure_node = None
    hc_wrong_node = None
    for _ in range(20):
        if cur['done']:
            break
        node = cur['question']['node']
        probe = node['probe']
        step_n = cur['question']['step']
        cmd = [sys.executable, '-B', str(diag_script), str(example), '--step', str(sess)]
        if step_n == 2:
            # Answer correctly with --confidence unsure -> must NOT become mastered
            unsure_node = node['id']
            ans = str(probe['answer']) if probe.get('kind') == 'short' else str(probe['correct'])
            cmd += ['--answer', ans, '--confidence', 'unsure']
        elif step_n == 3:
            # Answer wrongly with --confidence sure -> must trigger high_confidence_misconceptions
            hc_wrong_node = node['id']
            if probe.get('kind') == 'short':
                mvals = probe.get('misconceptionValues') or []
                ans = str(mvals[0]['value']) if mvals else str(float(probe['answer']) + 99)
            else:
                ans = str((probe['correct'] + 1) % len(probe['options']))
            cmd += ['--answer', ans, '--confidence', 'sure']
        elif step_n % 3 == 0:
            ans = str(probe['answer']) if probe.get('kind') == 'short' else str(probe['correct'])
            cmd += ['--answer', ans, '--confidence', 'sure']
        else:
            cmd += ['--answer', 'dk']
        cur = json.loads(subprocess.check_output(cmd, cwd=work, encoding='utf8'))
    if not cur['done'] or 'frontier' not in cur['profile']:
        raise RuntimeError('진단 수렴 및 프로필 생성 실패')
    prof = cur['profile']
    if prof.get('version') != 3 or prof.get('engine') != 'junction-tree':
        raise RuntimeError('진단 v3 프로필 버전/엔진 정보 누락')
    cov = prof.get('coverage', {})
    if cov.get('tracks_covered') != cov.get('tracks_total') or cov.get('tracks_total', 0) < 3:
        raise RuntimeError(f'전 트랙 직접 커버리지 미달: {cov}')
    if unsure_node and prof['nodes'][unsure_node]['status'] == 'mastered':
        raise RuntimeError('헷갈림 정답이 mastered로 잘못 승격됨')
    if hc_wrong_node and not any(x['node'] == hc_wrong_node for x in prof.get('high_confidence_misconceptions', [])):
        raise RuntimeError('고확신 오개념 기록 누락')
    if not isinstance(prof.get('skill_breakdown'), dict) or not prof['skill_breakdown']:
        raise RuntimeError('concept/compute 역량 분해 누락')
    if not prof.get('learner_notes') or prof['learner_notes'][0]['note'] != '개념 자체를 전혀 모르겠음':
        raise RuntimeError('학습자 문항별 자유 메모(learner_notes) 누락')
    if prof.get('overall_note') != '용어부터 설명해 주세요':
        raise RuntimeError('학습자 전체 추가 메모(overall_note) 누락')
    # Verify deep_base root gap escalates to needs_deeper_drill
    sess_dk = work / 'diag-all-dk.json'
    c_dk = json.loads(subprocess.check_output(
        [sys.executable, '-B', str(diag_script), str(example), '--step', str(sess_dk)], cwd=work, encoding='utf8'))
    for _ in range(20):
        if c_dk['done']:
            break
        c_dk = json.loads(subprocess.check_output(
            [sys.executable, '-B', str(diag_script), str(example), '--step', str(sess_dk), '--answer', 'dk'], cwd=work, encoding='utf8'))
    if not c_dk['profile'].get('needs_deeper_drill'):
        raise RuntimeError('최하단 선수 구멍 2차 드릴 플래그(needs_deeper_drill) 누락')
    # Negative DAG & v2 probe rejection checks
    base = json.loads(example.read_text(encoding='utf8'))
    mcq_idx = next(i for i, n in enumerate(base['nodes']) if n['probe'].get('kind', 'mcq') == 'mcq')
    short_idx = next(i for i, n in enumerate(base['nodes']) if n['probe'].get('kind') == 'short')
    bad_cases = []
    # 1. same-layer cycle (nodes[0] and nodes[1] are both deep_base)
    d = deepcopy(base); d['nodes'][0]['prereqs'] = [d['nodes'][1]['id']]; d['nodes'][1]['prereqs'] = [d['nodes'][0]['id']]; bad_cases.append(('순환', d))
    # 2. layer inversion
    d = deepcopy(base); d['nodes'][0]['prereqs'] = ['pde-2d-box']; bad_cases.append(('더 높은 계층', d))
    # 3. exposed raw ASCII math
    d = deepcopy(base); d['nodes'][0]['probe']['prompt'] += ' 종료 시각 t_f에서 확인합니다.'; bad_cases.append(('그대로 노출', d))
    # 4. non-null misconception at correct index (on MCQ node)
    d = deepcopy(base); cidx = d['nodes'][mcq_idx]['probe']['correct']; d['nodes'][mcq_idx]['probe']['misconceptions'][cidx] = 'bad'; bad_cases.append(('null', d))
    # 5. missing target layer
    d = deepcopy(base)
    for n in d['nodes']:
        if n['layer'] == 'target':
            n['layer'] = 'midterm'
    bad_cases.append(('target', d))
    # 6. invalid correct index (on MCQ node)
    d = deepcopy(base); d['nodes'][mcq_idx]['probe']['correct'] = 9; bad_cases.append(('correct', d))
    # 7. MCQ length bias rejection
    d = deepcopy(base); ci = d['nodes'][mcq_idx]['probe']['correct']
    d['nodes'][mcq_idx]['probe']['options'] = ['아니다', '없다', '모두 같다', '변하지 않는다']
    d['nodes'][mcq_idx]['probe']['options'][ci] = '아주 자세하고 길게 조건과 이유를 모두 설명해 놓아서 눈치로 찍을 수 있는 정답 보기입니다'
    bad_cases.append(('길이 편향', d))
    # 8. invalid short probe answer
    d = deepcopy(base); d['nodes'][short_idx]['probe']['answer'] = 'not-a-number'; bad_cases.append(('숫자', d))
    # 9. duplicate hard + soft prereq overlap
    d = deepcopy(base); d['nodes'][3]['softPrereqs'] = list(d['nodes'][3]['prereqs']); bad_cases.append(('중복', d))
    # 10. undeclared track id
    d = deepcopy(base); d['nodes'][0]['track'] = 'missing-track'; bad_cases.append(('알 수 없는 track', d))
    bad_file = work / 'bad-diag.json'
    for reason, obj in bad_cases:
        bad_file.write_text(json.dumps(obj, ensure_ascii=False), encoding='utf8')
        r = subprocess.run([sys.executable, '-B', str(diag_script), str(bad_file), '--check'],
                           cwd=work, capture_output=True, encoding='utf8')
        if r.returncode == 0 or reason not in (r.stderr + r.stdout):
            raise RuntimeError(f'진단 오류 거절 실패: {reason} / {r.stderr}')
    # Profile-vs-lesson hidden-detail audit check
    prof_path = work / 'prof.json'
    prof_path.write_text(json.dumps({
        'nodes': {'eigen-mode': {'name': '고유값과 고유벡터', 'layer': 'foundation', 'p': 0.1, 'status': 'gap'}},
        'recommendations': {'standalone_prereq_lessons': ['eigen-mode']}
    }, ensure_ascii=False), encoding='utf8')
    lesson_path = work / 'lesson-gap.json'
    lesson_path.write_text(json.dumps({
        'intro': '열전도 문제를 풉니다.',
        'sections': [{'id': 's1', 'title': '풀이', 'blocks': [
            {'type': 'p', 'text': '바로 행렬을 풉니다.'},
            {'type': 'detail', 'title': '참고', 'blocks': [{'type': 'p', 'text': '고유값과 고유벡터 설명은 접힘 안에만 있습니다.'}]}
        ]}]
    }, ensure_ascii=False), encoding='utf8')
    r = subprocess.run([sys.executable, '-B', str(diag_script), str(example), '--check-lesson', str(lesson_path), '--profile', str(prof_path)],
                       cwd=work, capture_output=True, encoding='utf8')
    if r.returncode == 0 or '접힘(detail)' not in r.stdout:
        raise RuntimeError('진단 구멍 detail 은폐 검사 실패')
    print('적응형 진단 · KST 하향 드릴·오류 거절', len(bad_cases), '건·프로필 대조·오프라인 HTML 통과')


def main():
    with tempfile.TemporaryDirectory(prefix='engineering lesson ') as tmp:
        work=Path(tmp)
        release_checks(work)
        diagnostic_checks(work)
        for name in ['charging','wall','difference','pages','flow','grade','rc-example','prose-example']:
            result=work/(name+'.html')
            run(work,REF/(name+'.json'),result)
            if '<!--LESSON_DATA-->' in result.read_text(encoding='utf8') or 'id="lesson-data"' not in result.read_text(encoding='utf8'):
                raise RuntimeError('원고 삽입 실패 '+name)
            previous=result.read_bytes()
            run(work,REF/(name+'.json'),result)
            if previous!=result.read_bytes():
                raise RuntimeError('비결정적 결과 '+name)
            if name!='rc-example':
                subprocess.check_output([sys.executable,'-B',str(RENDER),str(REF/(name+'.json')),'--focus'],
                                        cwd=work,encoding='utf8')
                proof=subprocess.check_output([sys.executable,'-B',str(RENDER),str(REF/(name+'.json')),'--proof'],
                                              cwd=work,encoding='utf8')
                if '## 연습 질문' not in proof or 'data:image/' in proof or (
                        name=='charging' and '교정 전용 · 수치 전환' not in proof):
                    raise RuntimeError('기본 경로 교정 오류 '+name)
        small=(REF/'manuscript.md').read_text(encoding='utf8').split('```json')[1].split('```')[0]
        src=work/'새 수업 원고.json'
        # Use the actual distributable example. Invalid motion maps must fail
        # before an HTML file is created, with a useful author-facing reason.
        circuit=json.loads((REF/'charging.json').read_text(encoding='utf8'))
        prose_checks(work)
        connection_checks(work)
        experiment_checks(work)
        motion_checks(work)
        example=deepcopy(circuit)
        sample=(REF/'transform.md').read_text(encoding='utf8').split('```json')[1].split('```')[0]
        example['sections'][2]['blocks'][1]['blocks'][1]=json.loads(sample)
        src.write_text(json.dumps(example,ensure_ascii=False),encoding='utf8')
        run(work,src,work/'부분식.html')
        invalid=[
            ('[기호식, 짧은 뜻, 풀이]',lambda t,a,b,c:a.update(meanings=[['s','현재 위치']])),
            ('연결 기호',lambda t,a,b,c:a.update(meanings=['→',['s','현재 위치','현재의 위치입니다.']])),
            ('연결 기호',lambda t,a,b,c:a.update(meanings=[['s','위치','위치입니다.'],'+'])),
            ('표시할 식',lambda t,a,b,c:a.update(meanings=[[r'\pick{x}{s}','현재 위치','위치입니다.']])),
            ('1~3개',lambda t,a,b,c:a.update(meanings=[['s','위치','위치입니다.']]*4)),
            ('together',lambda t,a,b,c:b['paths'][0].update(together='yes')),
            ('이 식에 없는 부분식',lambda t,a,b,c:a['paths'][0].update({'from':['missing']})),
            ('이 식에 없는 부분식',lambda t,a,b,c:b['paths'][0].update(to=['missing'])),
            ('도착 또는 소거',lambda t,a,b,c:b['paths'][0].update(cancel='0')),
            ('도착 또는 소거',lambda t,a,b,c:b['paths'][0].pop('to')),
            ('중복 또는 겹친',lambda t,a,b,c:a['paths'][1].update({'from':['source']})),
            ('중복 또는 겹친',lambda t,a,b,c:c['paths'][0].update({'from':['rate','negative','value']})),
            ('여러 항이 동시에',lambda t,a,b,c:b['paths'][0].update(to=['negative','rate'])),
            ('중복',lambda t,a,b,c:t['start'].__setitem__(0,r'\pick{source}{v}')),
            ('빈 부분식',lambda t,a,b,c:t['start'].__setitem__(0,r'\pick{extra}{ }')),
            ('부분식',lambda t,a,b,c:t['start'].__setitem__(0,r'\pick{1-invalid}{x}')),
            ('출발이나 도착에 쓰이지',lambda t,a,b,c:t['start'].__setitem__(0,r'\pick{extra}{v}')),
            ('상쇄는 0',lambda t,a,b,c:b.update(paths=[{'from':['minus'],'cancel':'0'}])),
            ('상쇄는 0',lambda t,a,b,c:b.update(paths=[{'from':['constant','minus'],'cancel':'2'}])),
            ('출발식 번호',lambda t,a,b,c:b.update(base=2)),
            ('새 구간',lambda t,a,b,c:b.update(base=0)),
            ('경로 이름',lambda t,a,b,c:a['paths'][1].pop('label')),
            ('서로 다른',lambda t,a,b,c:a['paths'][1].update(label=a['paths'][0]['label'])),
            ('함께 쓰는 식에 겹친',lambda t,a,b,c:c.update(given=['y',r'\pick{rate}{z}'])),
            ('함께 쓰는 식에 쓰이지',lambda t,a,b,c:c['given'].__setitem__(0,r'\pick{z}{y}')),
            ('우변의 최상위',lambda t,a,b,c:c['next'].__setitem__(1,r'\pick{result}{a\evcut +b}')),
            ('우변의 최상위',lambda t,a,b,c:c['next'].__setitem__(0,r'a\evcut+b')),
            ('우변의 최상위',lambda t,a,b,c:c['next'].__setitem__(1,r'a\evcut \evcut+b')),
            ('다음 연산자',lambda t,a,b,c:c['next'].__setitem__(1,r'a\evcutb')),
            ('좌우변 두 칸',lambda t,a,b,c:c.update(next=['x'])),
            ('직접 HTML',lambda t,a,b,c:c['next'].__setitem__(0,r'\htmlData{evslot=z}{z}')),
        ]
        for reason,mutate in invalid:
            bad=deepcopy(circuit)
            t=bad['sections'][2]['blocks'][1]['blocks'][1]
            mutate(t,*t['moves'])
            src.write_text(json.dumps(bad,ensure_ascii=False),encoding='utf8')
            run(work,src,work/'bad-motion.html',False,reason)
        print('전개 연결 및 표기 오류 거절',len(invalid),'건')
        src.write_text(small,encoding='utf8')
        run(work,src,work/'논리.html')
        def focus(data,code):
            src.write_text(json.dumps(data),encoding='utf8')
            check=subprocess.run([sys.executable,'-B',str(RENDER),str(src),'--focus'],
                                 cwd=work,encoding='utf8',stdout=subprocess.PIPE)
            if check.returncode!=code:
                raise RuntimeError('초독 문단 검사 오류 '+check.stdout)
            return check.stdout
        draft=json.loads(small)
        prose={'type':'p','text':'재료가 달라지면 측정값도 반드시 바뀝니다. '+'$T$ '*5}
        grid={'type':'table','title':'센서 두 개','columns':['시각','왼쪽','오른쪽'],
              'rows':[['오전','$0$','정확히 $0$'],['오후','약 $-3$','약 $−3$']],'caption':'측정값의 차이를 봅니다.'}
        draft['sections'][0]['blocks'].extend([prose,grid])
        output=focus(draft,1)
        if not all(s in output for s in ['식 5곳','모든 행','측정값도 반드시']):
            raise RuntimeError('문단·표·조건 교정 누락')
        prose['text']='$T$ '*4+'변화량을 봅니다.'
        grid['rows'][1][2]='$3$'
        if '모든 행' in focus(draft,0):
            raise RuntimeError('부호가 다른 수치가 합쳐졌습니다.')
        sheet=json.loads(json.dumps(draft))
        body=sheet['sections'][0]['blocks']
        measurements={'type':'table','title':'세 센서의 출력','columns':['시각','가','나','다'],
                      'rows':[['오전','−2','$3$','1'],['정오','0','1','5'],['오후','1','2','약 3 V']],
                      'caption':'시간에 따라 어느 방향으로 변할까요?'}
        body.append(measurements)
        if '본문에서 비교할 수치 9칸' not in focus(sheet,1):
            raise RuntimeError('숫자가 반복되는 표를 놓쳤습니다.')
        body[-1]={'type':'detail','title':'세 센서의 값은?','blocks':[measurements]}
        focus(sheet,0)
        body[-1]=dict(measurements,rows=[[k,'0','1','0'] for k in '가나다'])
        focus(sheet,0)  # A truth table can be the smallest useful diagram.
        draft['intro']='전압 $V$와 전류 $I$로 전력 $P$를 구합니다.'
        if '도입 · 식 3곳' not in focus(draft,1):
            raise RuntimeError('도입 식 수 누락')
        draft['intro']='전압 $V$와 전류 $I$가 함께 올라가면 어떻게 될까요?'
        focus(draft,0)
        prose['text']='x^(2)(t_a)와 온도 T_{i}를 비교합니다.'
        if '그대로 노출' not in focus(draft,1):
            raise RuntimeError('평문에 남은 지수 표기 누락')
        prose['text']='프로그램 코드의 x^(2)와 수식 $T_{i}$를 구분합니다.'
        focus(draft,0)
        prose['text']='sensor_id, A_B_C, input_x, x_i, x^2'
        focus(draft,0)
        prose['text']='측정 간격이 바뀌면 결과를 보장할 수 없습니다. 반드시 더 측정해야 합니다.'
        grid['rows'][1]=['반올림 전 참값','$0.333$','0']
        found=focus(draft,1)
        if not all(k in found for k in ('표시값을 구분','보장 범위와 다음 단정','반드시 더 측정')):
            raise RuntimeError('표 안의 정밀도와 뒤 문장 단정 대조 누락')
        for label,value in [('유한소수인 참값','0.125'),('정확한 값',r'$1/3 \approx 0.333$'),
                            ('참값','0.333…'),('반올림 전 값','약 −0.167')]:
            grid['rows'][1]=[label,value,'0']
            focus(draft,0)
        prose['text']='측정값은 0.667 V입니다. 참값과 비교해 봅니다.'
        focus(draft,0)
        demo=json.loads(json.dumps(draft))
        demo['hero']={'type':'plot','title':'전류를 올릴 때의 변화',
                      'xLabel':'전류 크기 (A)','yLabel':'출력 (V)','x':[-1,0,1,2,3],
                      'series':[{'name':'가','values':[1,0,-1,0,3]},
                                {'name':'나','values':[1,0,1],'end':2}],
                      'start':3,'caption':'두 전류를 비교합니다.'}
        text=focus(demo,1)
        if not all(s in text for s in ('음수 표본','같은 양수','3 → 3','나 ·')):
            raise RuntimeError('첫 그림의 부호·끝점 대조 누락')
        demo['hero']['xLabel']='전류 크기의 변화 (A)'
        focus(demo,0)
        demo['hero']['xLabel']='전류 (A)'
        demo['hero']['series'][0]['values']=[1,0,-1e-16,0,3]
        if '같은 양수' in focus(demo,0):
            raise RuntimeError('반올림 잔차를 부호 변화로 오인했습니다.')
        comparison=json.loads((REF/'grade.json').read_text(encoding='utf8'))
        operation=next(b for s in comparison['sections'] for b in s['blocks'] if b['type']=='derive')
        # The equations are necessary. Their explanations can repeat them
        # individually or pile up across rows, even with short paragraphs.
        grading=comparison.pop('review')
        saved=dict(operation['steps'][0])
        operation['steps'][0]['whyNum']='반올림 전 값 0.333을 두 배 합니다.'
        if '표시값을 구분' not in focus(comparison,1):
            raise RuntimeError('수치 전환 정밀도 확인 누락')
        operation['steps'][0]['whyNum']='첫 항 k^(1)(s)만 바꿉니다.'
        if 'whyNum' not in focus(comparison,1):
            raise RuntimeError('수치 전환 기호 확인 누락')
        operation['steps'][0]=saved
        repeated=json.loads(json.dumps(comparison))
        pair=next(b for sec in repeated['sections'] for b in sec['blocks'] if b['type']=='derive')['steps'][:2]
        for k,step in enumerate(pair):
            step.pop('whyNum',None)
            for a,num in zip(step['rhs'],(['1+2'],['1','+2'])[k]):
                a['num']=num
        if '숫자 전환 1–2줄' not in focus(repeated,1):
            raise RuntimeError('수치 전환에서 사라진 연산 누락')
        pair[1]['whyNum']='같은 값을 다른 기호로 읽으므로 수치는 달라지지 않습니다.'
        focus(repeated,0)
        steps=operation['steps']
        saved=[s['why'] for s in steps]
        steps[0]['why']='위 식의 길이는 '+'$d$ '*4+'입니다.'
        if '전개 해설 1줄 · 식 4곳' not in focus(comparison,1):
            raise RuntimeError('전개 한 줄 해설의 반복 누락')
        for step,n in zip(steps,[3,2,3]):
            step['why']='길이와 높이를 '+'$d$ '*n+'로 표시합니다.'
        if '전개 해설 1–3줄 · 식 8곳' not in focus(comparison,1):
            raise RuntimeError('전개 해설의 연속 반복 누락')
        steps[2]['why']='두 기준이 같은 거리를 가리킵니다.'
        focus(comparison,0)
        for step,reason in zip(steps,saved):
            step['why']=reason
        comparison['review']=grading
        pair=operation['steps'][1]
        pair['rhs'][0]['num']='−0.13'
        pair['rhs'][1]['num']='+0.67'
        pair['whyNum']='반올림하기 전의 합은 0.535입니다.'
        proof=focus(comparison,0)
        if not all(x in proof for x in ('비교 그림 1','학생 설명','저자 기록','-0.13+0.67 = 0.54','0.535')):
            raise RuntimeError('패널 조건 대조나 표시값 재계산 누락')
        pair['rhs'][1]['num']='+0.67/2'
        if '화면에 보이는 수만' in focus(comparison,0):
            raise RuntimeError('단순 합이 아닌 식을 잘못 계산했습니다.')
        # Editorial metadata stays with the editable source. Same content
        # with or without the audit yields byte-identical student material.
        ramp=json.loads((REF/'grade.json').read_text(encoding='utf8'))
        notes=ramp.pop('review')
        src.write_text(json.dumps(ramp),encoding='utf8')
        run(work,src,work/'no-review.html')
        if (work/'no-review.html').read_bytes()!=(work/'grade.html').read_bytes():
            raise RuntimeError('교정용 필드가 수업 자료를 바꿨습니다.')
        def audit(path):
            return subprocess.check_output([sys.executable,'-B',str(RENDER),str(path),'--review'],
                                           cwd=work,encoding='utf8')
        results=audit(REF/'grade.json')
        lookup=json.loads(json.dumps(dict(ramp,review=notes)))
        lookup['sections'][-1]['blocks'].append(measurements)
        lookup['review']['lookups']={measurements['title']:'정오에 나 센서의 전압을 찾아 교정 기기에 입력한다.'}
        focus(lookup,0)
        extra=json.loads(json.dumps(draft))
        extra['symbols']['z']=['z','제트','전하량의 편차','C','음수이면 크기가 줄어든다']
        extra['sections'][0]['blocks'].extend([
            {'type':'p','text':'전하량과 감도를 구분합니다.','term':'감도','aside':'전하량이 변할 때 출력이 변하는 비율입니다.'},
            {'type':'equation','title':'전하량의 제곱','parts':[{'tex':'@z^2','note':'전하량과 같은 값'}]}])
        short=focus(extra,0)
        if not all(s in short for s in ('기호 @z','감도 ↔ 전하량','@z^2 ↔ 전하량')):
            raise RuntimeError('기호·용어·항별 설명의 대조가 누락되었습니다.')
        terms=[{'tex':'a','note':'기본 요금'},{'tex':'+','op':True},
               {'tex':'b @z^2','note':'편차로 인한 비용'},{'tex':'+','op':True},
               {'tex':'c','note':'유지비'}]
        reason={'type':'p','text':'앞의 두 항은 편차에 무관합니다.'}
        extra['sections'][0]['blocks'].extend([
            {'type':'equation','title':'세 비용','parts':terms},reason])
        mismatch=focus(extra,1)
        if not all(s in mismatch for s in ('위치로만 짚은 항','a〔기본 요금〕 + b @z^2〔편차로 인한 비용〕 + c〔유지비〕','첫 장면')):
            raise RuntimeError('도입 또는 식의 실제 순서와 지시어 대조가 누락되었습니다.')
        reason['text']='기본 요금과 유지비는 편차가 바뀌어도 그대로입니다.'
        focus(extra,0)
        reason['text']='앞의 두 항 중 편차에 따라 바뀌는 것은 $b @z^2$뿐입니다.'
        if '항의 순서 대조' not in focus(extra,0):
            raise RuntimeError('기호로 짚은 항도 순서와 뜻을 대조합니다.')
        terms[0]['tex']='a+d'
        reason['text']='앞의 세 항 중 편차에 따라 바뀌는 것은 $b @z^2$뿐입니다.'
        focus(extra,0)
        if not all(pair['because'] in results for pair in notes['questions']):
            raise RuntimeError('개별 질문의 근거가 교정본에 없습니다.')
        if ('검산 기록 미작성' not in audit(src) or notes['limit'] not in results
                or any(value not in results for value in notes['bridge'].values())
                or notes['checks'][0]['feasible'] not in results
                or notes['figures'][0]['edge'] not in results
                or any(option not in results for option in notes['checks'][0]['options'])):
            raise RuntimeError('그림·연습 검산 기록 누락')
        # Older reviews, before the two quotes were added, remain valid.
        original=dict(notes)
        original.pop('questions')
        bridge=original.pop('bridge')
        original['checks']=[{k:v for k,v in test.items() if k!='feasible'} for test in notes['checks']]
        src.write_text(json.dumps(dict(ramp,review=original)),encoding='utf8')
        if original['limit'] not in audit(src):
            raise RuntimeError('기존 검산 기록 누락')
        # Quotes use either manuscript IDs or the expanded proofreading form.
        for sym in ('@L','L'):
            trial=dict(notes,bridge=dict(bridge,support='수평으로 $'+sym+'$만큼 가서'))
            src.write_text(json.dumps(dict(ramp,review=trial)),encoding='utf8')
            if '수평으로 $L$만큼 가서' not in audit(src):
                raise RuntimeError('기본 경로 대조에서 기호 치환 누락')
        # Moving an indispensable reason to supplementary material must break
        # the proof, even if the exact words still exist in the file.
        move=json.loads(json.dumps(dict(ramp,review=notes)))
        move['sections'][-1]['blocks'][1]['steps'][0]['why']='길이가 바뀝니다.'
        move['sections'][-1]['blocks'].append({'type':'detail','title':'어디가 바뀌었나요?',
            'blocks':[{'type':'p','text':bridge['support']}]})
        src.write_text(json.dumps(move),encoding='utf8')
        run(work,src,work/'off-path.html',False,'review.bridge.support')
        # Review the exact words and quantities students will read. Deliberately
        # use a different presentation and examples than in the worked sample.
        claim=json.loads(json.dumps(ramp))
        claim['hero']={'type':'table','title':'두 번 측정한 저항',
                       'columns':['시점','저항'], 'rows':[['처음','1.5 Ω'],['나중','2 Ω']],
                       'caption':'같은 온도에서 비교합니다.'}
        claim['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'1.5 Ω에서 저항이 바뀌면 전류도 바뀝니다.'},
            {'type':'p','text':'측정 구간 전체에서 모든 값이 일정합니다.'}]
        claim['checks'][0]['feedback'][0]='전압은 항상 같습니다.'
        src.write_text(json.dumps(claim),encoding='utf8')
        printed=audit(src)
        expected=('처음 | 1.5 Ω','나중 | 2 Ω','1.5 Ω에서 저항이 바뀌면',
                  '측정 구간 전체에서','전압은 항상 같습니다.')
        if not all(word in printed for word in expected):
            raise RuntimeError('그림의 실제 값 또는 단정 문장 대조 누락')
        # A weak incidental phrase must not mask the later, stronger claim.
        draft=json.loads(json.dumps(ramp))
        draft['symbols']['T']=['T','티','보충에서만 쓰는 온도','K']
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'양변을 정리하면 부호가 바뀝니다.'},
            {'type':'p','text':'주위 조건이 달라지면 열평형이 더는 성립하지 않습니다.'},
            {'type':'p','text':'기준을 정할 수 없어 계산이 실패합니다.'},
            {'type':'p','text':'두 물체의 온도 차가 사라지면 열평형에 도달합니다.'},
            {'type':'detail','title':'단위는 무엇인가요?',
             'blocks':[{'type':'p','text':'절대 온도 $@T$의 단위는 K입니다.'}]}]
        q=draft['checks'][0]
        q['prompt']='두 물체의 온도 차가 사라지면 어떻게 됩니까?'
        q['options'][q['correct']]='열평형에 도달합니다.'
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if ('주위 조건이 달라지면 열평형이 더는 성립하지 않습니다.' not in printed
                or '계산이 실패합니다.' not in printed or '기본 설명에 없는 기호 · @T' not in printed
                or '→ 올라간 높이' not in printed
                or '두 물체의 온도 차가 사라지면 열평형에 도달합니다.' not in printed):
            raise RuntimeError('긴 원고에서 단정·기호 첫 사용·이미 푼 상황 검토 누락')
        # A single reading need not determine what happens on either side.
        draft['title']='센서로 이동 방향을 정할 수 없을까?'
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'방향을 달리해도 한 점에서 전체 길이를 알 수 없습니다.'},
            {'type':'p','text':'한 순간 높이가 기준에 닿으면 이동 방향이 바뀝니다.'}]
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if ('한 순간 높이가 기준에 닿으면 이동 방향이 바뀝니다.' not in printed
                or '같은 관측값을 내는 두 경우' not in printed
                or '가능한 답이 여럿인가' not in printed):
            raise RuntimeError('관측과 주변 변화 또는 제목의 단정 검토 누락')
        # An explanatory table may give away the answer even though unrelated
        # introductory words are a closer lexical match for the new question.
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'두 물체의 온도 차가 사라지면 어떻게 됩니까?'},
            {'type':'table','title':'관찰할 변화','columns':['상태','현상'],
             'caption':'외부와 열을 주고받지 않는 두 물체를 봅니다.',
             'rows':[['평형','두 접촉면의 온도가 같으므로 열의 순이동도 멈춥니다.'],
                     ['과도','열이 이동합니다.']]}]
        q['feedback'][q['correct']]='두 접촉면의 온도가 같으므로 열의 순이동도 멈춥니다.'
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if not any('연결된 표현 후보' in s and '순이동도' in s for s in printed.splitlines()):
            raise RuntimeError('정답 해설에 있는 추론을 미리 제공하는 표 누락')
        # A true exact decimal is fine. Flag candidates for human review,
        # including the second table and the alternate numerical explanation.
        precision=json.loads(json.dumps(ramp))
        precision['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'정확히 일치합니다.'},
            {'type':'p','text':'뜀폭은 0.375 m입니다.'},
            {'type':'table','title':'두 간격','columns':['구간','측정 거리'],
             'rows':[['일치하는 한 쌍','0.125 m'],['반올림 전 참값','0.333 m']],
             'caption':'수평 거리입니다.'}]
        precision['sections'][-1]['blocks'][1]['steps'][0]['whyNum']='정확한 거리 비는 0.667입니다.'
        src.write_text(json.dumps(precision),encoding='utf8')
        lines=audit(src).split('표시한 자릿수로 다시 계산')[-1].split('기호를 처음')[0]
        if '참값 0.333 m' not in lines or '0.667' not in lines or '0.375' in lines:
            raise RuntimeError('표의 행과 수치 전환에 표시한 정밀도 검토 누락')
        prose=json.loads(json.dumps(ramp))
        steps=prose['sections'][-1]['blocks'][1]['steps']
        steps[0]['why']='y_{2}는 두 번째 값입니다.'
        steps[1]['why']='scale_factor 변수와 $y_{2}$를 구별합니다.'
        src.write_text(json.dumps(prose),encoding='utf8')
        alerts=[line for line in audit(src).splitlines() if '일반 글자에 남은 수식 후보' in line]
        if len(alerts)!=1 or 'y_{2}' not in alerts[0] or 'scale_factor' in alerts[0]:
            raise RuntimeError('본문 수식과 평문 코드 구별 누락')
        prose['intro']='출발 높이 $y=1$에서 $x=1$과 $x=2$를 비교합니다.'
        prose['hero']['caption']='거리 $x=1$과 $x=2$에서 비교합니다.'
        prose['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'구간 A의 높이는 $1$, $2$, $3$, $4$입니다.'},
            {'type':'detail','title':'다른 조건은?', 'blocks':[
                {'type':'p','text':'접혀 있는 $1$과 $2$는 빼야 합니다.'}]},
            {'type':'p','text':'구간 B의 높이는 $5$, $6$, $7$, $8$입니다.'},
            {'type':'p','text':'입력이 주기적이면 출력도 주기적이 됩니다.'}]
        src.write_text(json.dumps(prose),encoding='utf8')
        audit_text=audit(src)
        if ('첫 그림 앞뒤' not in audit_text or '식 8곳 · 구간 A의 높이는 ▢' not in audit_text
                or '부분의 성질이 최종 결과' not in audit_text):
            raise RuntimeError('인접한 문단의 식 반복 또는 합성 과정의 가정 검토 누락')
        rejected_reviews=[
            dict(notes,lookups=[]),
            dict(notes,lookups={'없는 표':'두 시각의 출력값'}),
            dict(notes,questions=[]),
            dict(notes,questions=[notes['questions'][0]]*2),
            dict(notes,questions=[dict(ask='분모는?',because='빗면 길이가 5 m이고 높이가 3 m라면')]),
            dict(notes,questions=[dict(ask='수평 거리는?',because=ramp['sections'][0]['blocks'][0]['aside'])]),
            dict(notes,questions=[dict(ask='각도는?',because=notes['limit'])]),
            dict(notes,questions=[dict(ask='어느 양?',because=ramp['sections'][0]['title'])]),
            dict(notes,checks=[dict(notes['checks'][0],retained=' ')]),
            dict(notes,checks=[dict(notes['checks'][0],retained=notes['checks'][0]['change'])]),
            dict(notes,checks=[dict(notes['checks'][0],retained=notes['checks'][0]['feasible'])]),
            dict(notes,checks=[dict(notes['checks'][0],feasible=' ')]),
            dict(notes,checks=[dict(notes['checks'][0],feasible=notes['checks'][0]['change'])]),
            dict(notes,bridge={}),dict(notes,bridge=dict(bridge,test=' ')),
            dict(notes,bridge=dict(bridge,support=bridge['claim'])),
            dict(notes,bridge=dict(bridge,support='각도까지 두 배라고 할 수는 없습니다.')),
            dict(notes,bridge=dict(bridge,claim=ramp['conditions'])),
            dict(notes,bridge=dict(bridge,claim=ramp['checks'][0]['feedback'][1])),
            dict(notes,bridge=dict(bridge,claim=notes['limit'])),
            dict(notes,bridge=dict(bridge,claim='삭제된 결론')),
            dict(notes,limit=''),dict(notes,premise=' '),dict(notes,figures=[]),
            dict(notes,figures=[{'setup':'x','edge':'x'}]),dict(notes,checks=[]),
            dict(notes,checks=[{'change':'x','options':['x','y']}]),
            dict(notes,checks=[{'change':'x','options':['x','x','z']}]),
            dict(notes,checks=[{'change':'x','options':['x','y','']}])
        ]
        for invalid in rejected_reviews:
            src.write_text(json.dumps(dict(ramp,review=invalid)),encoding='utf8')
            run(work,src,work/'reject.html',False)
        sample=json.loads((REF/'charging.json').read_text(encoding='utf8'))
        def compiled(name):
            source=(work/(name+'.html')).read_text(encoding='utf8')
            return json.loads(source.split('id="lesson-data">',1)[1].split('</script>',1)[0])
        if compiled('charging')['hero']['series'][0]['note']!=sample['hero']['series'][0]['note']:
            raise RuntimeError('그래프의 계산 근거 누락')
        ramps=compiled('grade')['hero']
        index=ramp['hero']['probe']['values'].index('4/3')
        if (ramps['probe']['values'][index]!=4/3 or
                ramps['probe']['readouts'][index]!='4/3 ≈ 1.33333' or
                ramps['panels'][0]['items'][-1]['frames'][index][1]!=.65+4/3):
            raise RuntimeError('좌표 계산에 표시용 근사값 사용')
        marked=json.loads(json.dumps(sample))
        marked['hero'].update(markers=[0,10,20],markerLabel='비교 시각')
        src.write_text(json.dumps(marked),encoding='utf8')
        run(work,src,work/'관측 시각.html')
        # Editorial warnings are never a grading shortcut. Check that adding
        # a new parameter does not flag a legitimate transfer question.
        reviewed=json.loads(json.dumps(sample))
        nested=reviewed['sections'][0]['blocks'][1]['blocks']
        nested.append({'type':'p','text':r'$@R = 1200$인 경우를 이미 풀었습니다.'})
        q=reviewed['checks'][0]
        for prompt,expected in [('$@R=1200$일 때의 결과는?',True),
                              ('$@R=1200$이고 시간은 5초라면?',False),
                              ('$@R=120$일 때는?',False)]:
            q['prompt']=prompt
            src.write_text(json.dumps(reviewed),encoding='utf8')
            output=subprocess.check_output([sys.executable,'-B',str(RENDER),str(src),'--check'],
                                           cwd=work,encoding='utf8')
            if ('연습 1번의 조건' in output)!=expected:
                raise RuntimeError('보충·연습 조건 대조 오류 '+prompt)
        reviewed=json.loads(json.dumps(sample))
        derivation=reviewed['sections'][1]['blocks'][1]
        derivation['numericLabel']='저항을 1200 Ω으로 바꿔 0.6 V에서 계산'
        first,step=derivation['steps']
        first['rhs'][0]['num']=r'\dfrac{1-0.6}{1200}'
        first['whyNum']='저항을 1200 Ω으로 바꿉니다. 산술에는 분수를 그대로 씁니다.'
        step.update(opNum='≈',whyNum='표시는 소수 셋째 자리로 반올림합니다.')
        step['rhs'][0]['num']='0.333'
        src.write_text(json.dumps(reviewed),encoding='utf8')
        output=subprocess.check_output([sys.executable,'-B',str(RENDER),str(src),'--proof'],
                                       cwd=work,encoding='utf8')
        if '≈ 0.333' not in output or '소수 셋째 자리' not in output:
            raise RuntimeError('기호식과 수치식 관계 분리 오류')
        sample_math=json.loads((REF/'charging.json').read_text(encoding='utf8'))
        sample_math['sections'][0]['blocks'][0]['text']=r'$\dot{V_C}=\frac{1}{@R}\sqrt{@V}$, $\ddot{\tau}$, $\dot V$'
        src.write_text(json.dumps(sample_math),encoding='utf8')
        run(work,src,work/'braces.html')
        eq=next(i for i,b in enumerate(sample['sections'][0]['blocks']) if b['type']=='equation')
        term=['sections',0,'blocks',eq,'parts',0,'explain']
        cases=[
            (term,['이유','x']),
            (term,['이유','$x$','해석']),
            (term,['이유','@Unknown','해석']),
            (['intro'],r'변화율 $\dot V_C$'),
            (['intro'],r'두 번째 미분 $\ddot @V$'),
            (['intro'],r'제곱근 $\sqrt R$'),
            (['intro'],r'분모 $\frac{1}@V$'),
            (['intro'],r'분자 $\dfrac @I{2}$'),
            (['intro'],r'평균 $\bar \tau$'),
            (['sections',0,'blocks',0,'text'],'$@Unknown$'),
            (['sections',0,'blocks',0,'text'],'이것은 **전압 $@V$** 입니다.'),
            (['sections',0,'blocks',0,'text'],'기호 @V 를 확인합니다.'),
            (['sections',0,'blocks',0,'term'],'문장 속에 없는 낱말'),
            (['sections',0,'blocks',0,'more'],[{'type':'p','text':'더 보기'}]),
            (['sections',0,'blocks'],[{'type':'detail','title':'모두 접기','blocks':[{'type':'p','text':'숨김'}]}]),
            (['hero'],dict(type='compare',title='비교',caption='차이',unit='m',items=[dict(name='A',value=1),dict(name='B',value=True)])),
            (['hero'],dict(type='compare',title='비교',caption='차이',unit='m',items=[dict(name='A',value=1),dict(name='B',value=2)],highlight=2)),
            (['hero','xLabel'],'시간 $@t$ (s)'),
            (['hero','series',0,'name'],'$@V$ (V)'),
            (['hero','series',0,'note'],'$@unlisted$'),
            (['hero','series',0,'note'],'$@R'),
            (['sections',1,'blocks',1,'steps',1,'op'],r'\approx'),
            (['sections',1,'blocks',1,'steps',1,'opNum'],r'\approx'),
            (['sections',1,'blocks',1,'steps',1,'opNum'],'= ≈'),
            (['sections',1,'blocks',1,'title'],'전류 **비교**'),
            (['symbols','V',2],'전압 $V$'),
            (['hero','x',1],0),
            (['hero','yDirection'],'invert'),
            (['hero','markers'],[]),
            (['hero','markers'],[0,True]),
            (['hero','markers'],[0,2,2]),
            (['hero','markers'],[1,0]),
            (['hero','markers'],[0,9999]),
            (['hero','markerLabel'],'표본'),
            (['hero'],dict(marked['hero'],mode='dots')),
            (['hero'],dict(marked['hero'],markerLabel='$@V$')),
            (['hero','series',0,'expect',1,1],321),
            (['hero','series',0,'expr'],'__import__("sys").version'),
            (['hero','series',0,'expr'],'x/0'),
            (['hero','series',0,'end'],4),
            (['hero','series',0,'expr'],'exp(9999)'),
            (['sections',1,'id'],'current'),
            (['checks',0,'correct'],True),
            (['checks',0,'feedback'],['오답']),
            (['checks',0,'revisit'],'none'),
            (['verify',0,'expected'],99),
            (['version'],3),
            (['hero'],dict(type='image',file='../outside.png',alt='그림',title='범위',caption='확인'))
        ]
        nested={'type':'p','text':'숨겨진 문단'}
        for _ in range(4):
            nested={'type':'detail','title':'다음 단계','blocks':[nested]}
        cases.append((['sections',0,'blocks'],[{'type':'p','text':'본문'},nested]))
        sample.setdefault('constants',{})['L']=4
        model=json.loads((REF/'grade.json').read_text(encoding='utf8'))['hero']
        changing=json.loads(json.dumps(model))
        changing['probe']['observations']=['같은 기준을 유지합니다.']*len(changing['probe']['values'])
        changing['panels'][0]['items'][-1]['visibleAt']=[0,2]
        src.write_text(json.dumps(dict(sample,hero=changing,constants={'L':4,**sample.get('constants',{})})),encoding='utf8')
        run(work,src,work/'조절값별 설명.html')
        for indexes in ([-1],[True],[0,0],[12],[0,3,2],[]):
            invalid_model=json.loads(json.dumps(changing))
            invalid_model['panels'][0]['items'][-1]['visibleAt']=indexes
            cases.append((['hero'],invalid_model))
        changing['probe']['observations'].pop()
        cases.append((['hero'],changing))
        model.pop('probe')
        def panel(**obj):
            return [dict(name='비교',alt='상태 변화',items=[obj])]
        cases.extend([
            (['sections',1,'blocks',1,'focusStep'],n) for n in (-1,True,999)
        ])
        for obj in [dict(kind='rect',coords=[1,1,-1,2]),dict(kind='line',coords=[0,1,1,9]),
                    dict(kind='circle',coords=[2,1,2]),dict(kind='arc',coords=[2,2,2,0,'pi']),
                    dict(kind='point',coords=['q',1]),dict(kind='path',coords=[1,1]),
                    dict(kind='polygon',coords=[0,1,1,1]),dict(kind='label',coords=[1,1],text='$x$'),
                    dict(kind='line',coords=[0,0,'__import__("os")',2])]:
            cases.append((['hero'],dict(model,panels=panel(**obj))))
        for values,start,x in [([0,1],0,1),([0,1],-1,'q'),([2,1],0,'q'),([0,2,8],0,'q'),
                               (['1/2',.5],0,'q'),(['q',2],0,'q'),(['1/0',1],0,'q')]:
            cases.append((['hero'],dict(model,panels=panel(kind='point',coords=[x,1]),
                                        probe=dict(label='위치',values=values,start=start))))
        for route,bad in cases:
            data=json.loads(json.dumps(sample))
            cur=data
            for k in route[:-1]:
                cur=cur[k]
            cur[route[-1]]=bad
            src.write_text(json.dumps(data),encoding='utf8')
            run(work,src,work/'reject.html',False)
        for invalid in ['{"version":2,"version":2}', '{"version":2,"title":']:
            src.write_text(invalid,encoding='utf8')
            run(work,src,work/'reject.html',False)
        sample['intro']='앞 문장 </script><script> 뒤 문장'
        src.write_text(json.dumps(sample),encoding='utf8')
        run(work,src,work/'안전한 삽입.html')
        if sample['intro'] in (work/'안전한 삽입.html').read_text(encoding='utf8'):
            raise RuntimeError('스크립트 닫기 문자열 처리 실패')
        print('교과·설명 예제와 기존 예제 재생성 일치 · 최소 예제 · 잘못된 원고',
              len(cases)+3+len(rejected_reviews),'개 거부 · 검산 기록 분리와 데이터 삽입 검사 통과')


if __name__=='__main__':
    main()
