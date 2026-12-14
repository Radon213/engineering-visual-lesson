"""A compact scrubber for connected drawings.

The author computes each selectable position with the actual model. Only screen
coordinates may be simplified, to a tolerance measured against ALL those
positions. Text, discontinuities and equality cases are never interpolated.
"""
from math import isfinite
from bisect import bisect_left

# Artwork is part of the offline reader. A manuscript cannot supply an SVG, a
# URL, an event handler or executable code.
OBJECTS = set('''hiker guide flag camera peak pine hut watch car taxi cart sign gate pump
motor pin logbook coin ticket wind limit cone wheel goal calculator weigh measure lock rail lift spool coinblue station lamp probe brake hill therm controller wallet'''.split())

def follow(mark, axis, low, high, *, offset=0):
    """Drag along the actual (possibly nonlinear) track of a named point
    or built-in object. Offset is relative to the point or tile origin."""
    return dict(mark=mark,axis=axis,band=[low,high],offset=offset)


class Sweep:
    """cases are the exact reference settings, in slider order. Between any
    two neighbours 'between' supplies a valid explanation for the open interval.
    display=(first,last,decimals,unit) is optional for qualitative controls.
    grab=[x0,x1,top,bottom] follows horizontal motion. For a small vertical
    handle use [y0,y1,left,right,'y']. For nonlinear movement use follow().
    The rest of the figure scrolls.
    """
    def __init__(self, ends, between, *, ticks=400, display=None, grab=None, read=None):
        self.ends=list(ends)
        self.between=[dict(note=n,alt=a) for n,a in between]
        self.ticks=ticks
        self.display=None if display is None else list(display)
        self.grab=grab
        self.read=read

    def build(self, cases, frames, draw):
        n=self.ticks
        if not isinstance(n,int) or not 120<=n<=2000:
            raise ValueError('연속 조절에는 120~2000칸이 필요합니다.')
        params=[case[0] for case in cases]
        lo,hi=params[0],params[-1]
        if not lo<hi or any(b<=a for a,b in zip(params,params[1:])):
            raise ValueError('조절값을 작은 쪽에서 큰 쪽으로 정렬하세요.')
        at=[n*(v-lo)/(hi-lo) for v in params]
        if any(abs(x-round(x))>1e-7 for x in at):
            raise ValueError('경계가 정수 칸에 오도록 ticks를 조정하세요.')
        at=list(map(round,at))
        marks=[None]*(n+1)
        for i,f in zip(at,frames):
            marks[i]=f['marks']
        for i in range(n+1):
            if marks[i] is None:
                marks[i]=draw(lo+(hi-lo)*i/n)
        fields=[]
        def walk(path,vs):
            if all(x==vs[0] for x in vs[1:]):
                return
            if all(type(x) in (float,int) and isfinite(x) for x in vs):
                fields.append((path,vs))
            elif all(type(x)==list and len(x)==len(vs[0]) for x in vs):
                for j,children in enumerate(zip(*vs)):
                    walk(path+[j],children)
            else:
                raise ValueError('표식 순서·개수·이름·문구를 유지하고 좌표로 변화를 표현하세요. '+str(path))
        walk([],marks)
        if not fields:
            raise ValueError('조절하는 동안 변하는 표식이 없습니다.')
        # Simplify sets of coordinates together. Keep exact samples at every
        # named landmark, including interior equalities and hard stops.
        keys=set(at)
        pending=list(zip(at,at[1:]))
        while pending:
            a,b=pending.pop()
            if b-a<=1:
                continue
            worst=.008
            best=None
            for _,v in fields:
                slope=(v[b]-v[a])/(b-a)
                for j in range(a+1,b):
                    e=abs(v[j]-(v[a]+(j-a)*slope))
                    if e>worst:
                        worst,best=e,j
            if best is not None:
                keys.add(best)
                pending.extend([(a,best),(best,b)])
        rows=[[j]+[v[j] for _,v in fields] for j in sorted(keys)]
        return dict(at=at,ends=self.ends,between=self.between,display=self.display,
                    grab=self.grab,read=self.read,fields=[key for key,_ in fields],rows=rows)


def sample(fig,tick):
    """The same subdivision rule as the reader, also used by independent tests."""
    from copy import deepcopy
    s=fig['sweep']
    at=s['at']
    frames=fig['modes'][0]['frames']
    i=bisect_left(at,tick)
    if tick==at[i]:
        return frames[i]['marks']
    rows=s['rows']
    j=bisect_left([row[0] for row in rows],tick)
    lo,hi=rows[j-1],rows[j]
    f=(tick-lo[0])/(hi[0]-lo[0])
    out=deepcopy(frames[0]['marks'])
    for field,a,b in zip(s['fields'],lo[1:],hi[1:]):
        obj=out
        for k in field[:-1]:
            obj=obj[k]
        obj[field[-1]]=a+f*(b-a)
    return out


def validate_sweep(fig,path,plain,check_marks):
    def check(ok,reason):
        if not ok:
            raise ValueError(path+' · 연속 조절 · '+reason)
    def num(x):
        return type(x) in (int,float) and isfinite(x)
    def lab(x):
        plain(x,path+' 조절 안내')
    s=fig['sweep']
    check(type(s)==dict and set(s)=={'at','ends','display','grab','read','between','fields','rows'},
          '설정 항목을 확인하세요.')
    check(len(fig['modes'])==1 and not (set(fig)&{'drag','trace'}),'한 그림은 한 양을 조절합니다.')
    frames=fig['modes'][0]['frames']
    at=s['at']
    check(type(at)==list and len(at)==len(frames) and all(type(v)==int for v in at)
          and at[0]==0 and 120<=at[-1]<=2000 and all(b>a for a,b in zip(at,at[1:])),
          '대표 지점의 시작·끝·순서를 확인하세요.')
    check(type(s['ends'])==list and len(s['ends'])==2 and s['ends'][0]!=s['ends'][1],'다른 양끝 이름')
    for x in s['ends']: lab(x)
    check(type(s['between'])==list and len(s['between'])==len(at)-1,'경계 사이의 설명 수')
    for item in s['between']:
        check(type(item)==dict and set(item)=={'note','alt'},'중간 관찰과 대체 설명')
        lab(item['note'])
        lab(item['alt'])
    d=s['display']
    if d is not None:
        check(type(d)==list and len(d)==4 and num(d[0]) and num(d[1]) and d[0]!=d[1]
              and type(d[2])==int and 0<=d[2]<=5 and type(d[3])==str and len(d[3])<=12,'표시 범위·자릿수·단위')
        if d[3]:lab(d[3])
    g=s['grab']
    if g is not None and not isinstance(g,dict):
        check(type(g)==list and (len(g)==4 or (len(g)==5 and g[4]=='y')) and
              all(num(x) for x in g[:4]),'그림에서 끌 위치와 방향')
        vertical=len(g)==5
        along,across=(fig['height'],320) if vertical else (320,fig['height'])
        check(0<=g[0]<=along and 0<=g[1]<=along and abs(g[0]-g[1])>=24 and
              0<=g[2]<g[3]<=across and (not vertical or 24<=g[3]-g[2]<=56),
              '그림에서 끌 범위와 폭')
    base=frames[0]['marks']
    if s['read'] is not None:
        check(d and type(s['read'])==str and s['read'] and any(m[0]=='label' and m[1]==s['read'] for m in base),
              '조절값을 쓸 글자 이름')
    fields=s['fields']
    check(type(fields)==list and 1<=len(fields)<=8192,'움직이는 좌표 수')
    unique=set()
    for idx in fields:
        check(type(idx)==list and len(idx) in (2,3) and all(type(i)==int and i>=0 for i in idx)
              and idx[0]<len(base) and tuple(idx) not in unique,'좌표 번호와 중복')
        unique.add(tuple(idx))
        item=base[idx[0]]
        if item[0] in ('path','area'):
            check(len(idx)==3 and idx[1]==2 and idx[2]<len(item[2]),'경로 좌표')
        else:
            end={'line':5,'box':5,'point':3,'label':3,'prop':4}[item[0]]
            check(len(idx)==2 and 2<=idx[1]<=end,'움직일 수 없는 필드')
    rows=s['rows']
    check(type(rows)==list and 2<=len(rows)<=at[-1]+1,'표본 수')
    from copy import deepcopy
    cursor=-1
    keys=set()
    for row in rows:
        check(type(row)==list and len(row)==len(fields)+1 and type(row[0])==int
              and cursor<row[0]<=at[-1] and all(num(v) for v in row[1:]),'좌표별 표본')
        cursor=row[0]
        keys.add(cursor)
        marks=deepcopy(base)
        for idx,v in zip(fields,row[1:]):
            if len(idx)==2:marks[idx[0]][idx[1]]=v
            else:marks[idx[0]][idx[1]][idx[2]]=v
        check_marks(marks)
        if cursor in at:
            check(marks==frames[at.index(cursor)]['marks'],'대표 그림과 연속 표본이 다릅니다.')
    check(set(at)<=keys,'중간 경계를 정확히 보존하세요.')
    if isinstance(g,dict):
        check(set(g)=={'mark','axis','band','offset'} and type(g['mark'])==str and g['mark']
              and g['axis'] in ('x','y') and num(g['offset']),'끌 대상과 축')
        is_y=g['axis']=='y'
        along,across=(fig['height'],320) if is_y else (320,fig['height'])
        band=g['band']
        check(type(band)==list and len(band)==2 and all(num(x) for x in band)
              and 0<=band[0]<band[1]<=across and (not is_y or 24<=band[1]-band[0]<=56),
              '대상을 잡을 폭')
        ids=[i for i,m in enumerate(base) if m[1]==g['mark'] and m[0] in ('point','prop')]
        check(len(ids)==1,'끌 점 또는 물체는 하나여야 합니다.')
        key=[ids[0],3 if is_y else 2]
        check(key in fields,'선택한 축에 움직임이 없습니다.')
        i=1+fields.index(key)
        track=[r[i]+g['offset'] for r in rows]
        span=track[-1]-track[0]
        check(abs(span)>=20 and all(0<=v<=along for v in track)
              and all((b-a)*span>=0 for a,b in zip(track,track[1:])),
              '손으로 끌 때 하나의 위치에 두 조건이 대응하지 않도록 한 방향으로 움직이세요.')

