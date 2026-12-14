"""Finite, declarative linked-scene authoring. Pure Python, no runtime dependencies.

One index selects a complete, jointly computed observation. Coordinates in a
320-unit viewBox, y down. See references/experiments.md for author decisions.
"""
from math import hypot, isfinite


def q(x):
    v = round(x, 3)
    return int(v) if v == int(v) else v


def fmt(v, places=2):
    s = f'{v:.{places}f}'
    if '.' in s:
        s = s.rstrip('0').rstrip('.')
    return '0' if s == '-0' else s.replace('-', '−')


def samples(a, b, n):
    """n intervals, both endpoints. Compute rather than accumulate."""
    return [a + (b - a) * i / n for i in range(n + 1)]


class Drawing:
    """Marks have no executable path, style, foreign element or event string."""
    def __init__(self):
        self.marks = []

    def add(self, kind, name, *args):
        self.marks.append([kind, name, *args])

    def line(self, x, y, X, Y, color='rule', w=1.3, dash=False, name=''):
        self.add('line', name, q(x), q(y), q(X), q(Y), color, w, dash)

    def path(self, points, color='ink', w=2, dash=False, name=''):
        self.add('path', name, [q(c) for p in points for c in p], color, w, dash)

    def area(self, points, color='sea', name=''):
        self.add('area', name, [q(c) for p in points for c in p], color)

    def box(self, x, y, width, height, color='sea', name=''):
        self.add('box', name, q(x), q(y), q(width), q(height), color)

    def dot(self, x, y, color='blue', radius=4, shape='dot', name=''):
        self.add('point', name, q(x), q(y), color, radius, shape)

    def label(self, x, y, text, color='ink', anchor='middle', size=15, name=''):
        self.add('label', name, q(x), q(y), str(text), color, anchor, size)

    def arrow(self, x, y, X, Y, color='ink', w=1.8, head=6, name=''):
        length = hypot(X-x, Y-y)
        if length < .2:
            return
        r = min(head, length * .68)
        dx, dy = (X-x)*r/length, (Y-y)*r/length
        self.line(x, y, X-dx*.6, Y-dy*.6, color, w, name=name)
        self.area([(X,Y), (X-dx+.49*dy,Y-dy-.49*dx),
                   (X-dx-.49*dy,Y-dy+.49*dx)], color)

    def bracket(self, x, y, X, Y, color='ink', w=2, name=''):
        dx, dy = (0, 3.5) if y==Y else (3.5, 0)
        self.line(x, y, X, Y, color, w, name=name)
        self.line(x-dx, y-dy, x+dx, y+dy, color, w)
        self.line(X-dx, Y-dy, X+dx, Y+dy, color, w)

    def state(self, value, note, alt):
        return dict(marks=self.marks, value=value, note=note, alt=alt)

    def instant(self, x, value, note):
        """Marks at one instant on a second, left-to-right inspection axis."""
        return dict(x=q(x), value=value, note=note, marks=self.marks)


def mode(name, frames, stops):
    """Each named stop is an exact (possibly nonuniform) frame index."""
    return dict(name=name, frames=list(frames),
                stops=[dict(label=s, index=i) for s,i in stops])


def trace(button, control, start, stops, *, band, caption=None, areas=(), hide=()):
    """Re-use the same controls to inspect the cumulative part of a frame."""
    return dict(button=button, control=control, start=start, band=list(band),
                **({'caption':caption} if caption is not None else {}),
                areas=list(areas), hide=list(hide),
                stops=[dict(label=s, index=i) for s,i in stops])


def scene(title, caption, height, control, modes, start, *, base=None, drag=None, trace=None):
    """drag = (left, right, top, bottom) maps x to the shared frame index."""
    out = dict(type='experiment', title=title, caption=caption, height=height,
               control=control, modes=list(modes), start=start,
               base=base.marks if base is not None else [])
    if drag is not None:
        out['drag'] = [q(v) for v in drag]
    if trace is not None:
        out['trace'] = trace
    return out


def rationale(belief, contrast, alternative, fixed, without):
    return dict(belief=belief, contrast=contrast, alternative=alternative,
                fixed=fixed, without=without)


def pack_trace(b):
    """Share repeated drawing instructions in large, offline HTML only.

    A null in the template consumes the next original value. Mark arrays can
    vary freely in the manuscript. If their shapes differ keep them verbatim.
    """
    if not b.get('trace'):
        return
    rows=[r for m in b['modes'] for f in m['frames'] for r in f['trace']]
    if len(rows)<8:
        return
    notes=list(dict.fromkeys(row['note'] for row in rows))
    if len(notes)*2<len(rows):
        codes={s:i for i,s in enumerate(notes)}
        b['trace']['notes']=notes
        for row in rows:
            row['note']=codes[row['note']]
    shape=lambda row:[len(mark) for mark in row['marks']]
    first=shape(rows[0])
    if not all(shape(r)==first for r in rows):
        return
    layout=[m.copy() for m in rows[0]['marks']]
    dynamic=[]
    for i,mark in enumerate(layout):
        for j,value in enumerate(mark):
            if any(r['marks'][i][j]!=value for r in rows):
                mark[j]=None
                dynamic.append((i,j))
    b['trace']['layout']=layout
    for row in rows:
        marks=row.pop('marks')
        row['fields']=[marks[i][j] for i,j in dynamic]


# Kept here rather than in the renderer so an author can validate just the
# observation sequence while iterating on a diagram.
TONES = ('ink','rule','blue','rust','violet','sea','sand','mist','pale',
         'white','hint','hatch','stripes','muted')


def validate_scene(b, path, plain):
    def check(ok, what):
        if not ok:
            raise ValueError(path+' · '+what)

    def numeric(x, lo=0, hi=320):
        return type(x) in (int,float) and lo<=x<=hi and isfinite(x)

    def index(x, n):
        return type(x) is int and 0<=x<n

    h=b['height']
    check(numeric(h,80,450),'그림 높이 80~450')
    plain(b['control'],path+' 조절할 양')

    def xy(x, y):
        check(numeric(x) and numeric(y,0,h),'좌표 범위 '+str((x,y)))

    def marks(items, reserved=()):
        check(type(items) is list and len(items)<=600,'한 장면의 표식 수')
        seen=set(reserved)
        for m in items:
            check(isinstance(m,list) and len(m)>2,'표식 형식')
            k, tag, *v = m
            check(type(tag) is str and tag not in seen,'표식 이름 중복 '+str(tag))
            if tag:
                seen.add(tag)
            if k=='prop':
                from sweep import OBJECTS
                check('sweep' in b and len(v)==4,'조절 그림 속 물체')
                x,y,size,obj=v
                xy(x,y)
                check(isinstance(obj,str) and obj in OBJECTS,'동봉한 물체 이름을 확인하세요.')
                check(numeric(size,0,320) and x+size<=320.002 and y+size<=h+.002,'물체 범위 '+obj+' '+str(v[:3]))
                continue
            if k=='label':
                x,y,text,ink,align,size=v
                xy(x,y)
                plain(text,path+' 그림 글자')
                check(numeric(size,14,36) and align in ('start','middle','end'),'글자 크기·정렬')
            elif k=='point':
                x,y,ink,r,shape=v
                xy(x,y)
                check(numeric(r,1,32) and shape in ('dot','ring','diamond','knob','square'),'점 모양·반지름')
            elif k=='box':
                x,y,w,t,ink=v
                xy(x,y)
                check(numeric(w) and numeric(t,0,h) and x+w<=320.002 and y+t<=h+.002,'직사각형 범위')
            elif k=='line':
                x,y,X,Y,ink,w,dashed=v
                xy(x,y)
                xy(X,Y)
            elif k in ('path','area'):
                pts,ink,*tail=v
                check(isinstance(pts,list) and (4 if k=='path' else 6)<=len(pts)<=4096
                      and not len(pts)%2,'점 좌표 수')
                for i in range(0,len(pts),2):
                    xy(pts[i],pts[i+1])
                if k=='path':
                    w,dashed=tail
                else:
                    check(not tail,'면의 색만 지정')
            else:
                raise ValueError(path+' 알 수 없는 도형 '+str(k))
            if k in ('line','path'):
                check(numeric(w,.3,30) and type(dashed) is bool,'선 굵기·점선')
            check(ink in TONES and (k in ('area','box') or ink not in ('hatch','stripes')),'표식 색 '+str(ink))
        return seen

    shared=marks(b['base'])
    if 'drag' in b:
        check(isinstance(b['drag'],list) and len(b['drag'])==4,'조절 영역')
        x,X,y,Y=b['drag']
        xy(x,y)
        xy(X,Y)
        check(X>x and Y>y,'가로로 조절할 영역')
    def stop_list(stops,n):
        check(isinstance(stops,list) and 2<=len(stops)<=5,'관찰 지점 2~5개')
        used,targets=set(),set()
        for s in stops:
            check(isinstance(s,dict) and set(s)=={'label','index'} and index(s['index'],n),'지점 번호')
            plain(s['label'],path+' 지점')
            check(s['label'] not in used and s['index'] not in targets,'서로 다른 비교 지점을 고르세요.')
            used.add(s['label'])
            targets.add(s['index'])

    t=b.get('trace')
    nt=None
    available=set()
    if 'trace' in b:
        check(isinstance(t,dict) and set(t)-{'caption'}=={'button','control','start','stops','band','areas','hide'},'누적 추적 설정')
        if 'caption' in t:
            plain(t['caption'],path+' 추적 캡션')
        plain(t['button'],path+' 추적 버튼')
        plain(t['control'],path+' 추적축 이름')
        check(isinstance(t['band'],list) and len(t['band'])==2 and
              all(numeric(y,0,h) for y in t['band']) and t['band'][0]<t['band'][1],'추적 높이')
        for names in (t['areas'],t['hide']):
            check(isinstance(names,list) and all(type(s) is str and s for s in names)
                  and len(names)==len(set(names)),'추적용 표식 이름')
        check(not set(t['areas']).intersection(t['hide']),'추적할 면을 숨길 수 없습니다.')
    groups=b['modes']
    check(isinstance(groups,list) and 1<=len(groups)<=5,'대조 조건 1~5가지')
    n=None
    names=set()
    for group in groups:
        check(isinstance(group,dict) and set(group)=={'name','frames','stops'},'조건 형식')
        plain(group['name'],path+' 조건')
        check(group['name'] not in names,'조건 이름 중복')
        names.add(group['name'])
        frames=group['frames']
        check(isinstance(frames,list) and 2<=len(frames)<=501,'관찰 수 2~501')
        n=n or len(frames)
        check(n==len(frames) and index(b['start'],n),'대조할 조절축·첫 상태 번호')
        stop_list(group['stops'],n)
        notes=set()
        for f in frames:
            keys={'value','note','alt','marks'}
            if t:
                keys.add('trace')
            check(isinstance(f,dict) and set(f)==keys,'관찰 형식')
            for key in ('value','note','alt'):
                plain(f[key],path+' '+key)
            check(isinstance(f['marks'],list) and f['marks'] and f['alt']!=f['value'],'상태별 그림 대체 설명')
            notes.add(f['note'])
            tags=marks(f['marks'],shared)
            if t:
                rows=f['trace']
                check(isinstance(rows,list),'추적 행')
                if not rows:
                    continue  # A zero-length interval has no time to traverse.
                for kind,tag,*_ in f['marks']:
                    if tag in t['areas']:
                        check(kind=='area','누적 영역은 다각형이어야 합니다.')
                    available.add(tag)
                nt=nt or len(rows)
                check(2<=nt<=251 and nt==len(rows) and index(t['start'],nt),'추적축 눈금 또는 시작 번호')
                prev=-1
                for row in rows:
                    check(isinstance(row,dict) and set(row)=={'x','value','note','marks'},'추적 순간')
                    plain(row['value'],path+' 추적값')
                    plain(row['note'],path+' 추적 설명')
                    check(numeric(row['x']) and row['x']>prev,'추적 x는 왼쪽부터 증가')
                    prev=row['x']
                    check(row['marks'],'추적 표식')
                    marks(row['marks'],tags)
        check(len(notes)>1 and any(f['marks']!=frames[0]['marks'] for f in frames[1:]),
              '조절 전후에 실제 도형과 그 이유를 함께 바꾸세요.')
    if 'sweep' in b:
        from sweep import validate_sweep
        validate_sweep(b,path,plain,lambda shapes:marks(shapes,shared))
    if t:
        check(nt is not None and groups[0]['frames'][b['start']]['trace'],'첫 조건에 추적 구간이 필요합니다.')
        check(set(t['areas']+t['hide'])<=available,'추적 대상 이름을 확인하세요.')
        stop_list(t['stops'],nt)

