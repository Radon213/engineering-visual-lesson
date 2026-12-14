"""Turn an occurrence graph into seekable, sampled Manim translations.

Keep unmarked context in order on its own side of the equals sign. Match
only inside the author's routes. The same letter elsewhere is not a source.
"""
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import chain
import math

import numpy as np
import manim as m

from manim_tex import FPS, UNITS, between, compact, outline, clamp


def corridor(height):
    """Leave the baseline before passing over fixed neighbours. C2 joins."""
    def path(a, b, u):
        return a+(b-a)*(between(u,.13,.87) if height else u)+m.UP*height*math.sin(math.pi*u)
    return path


@lru_cache(maxsize=256)
def offsets(frames, start, stop, arc):
    # A shared unit translation is sampled by Manim itself. Each rigid group
    # reuses that motion in its own coordinate system, including during seeks.
    dot = m.VectorizedPoint()
    transform = m.Transform(dot, dot.copy().shift(m.RIGHT),
                            path_func=corridor(arc), rate_func=m.rate_functions.ease_in_out_sine)
    transform.begin()
    rows = []
    for i in range(frames+1):
        transform.interpolate(clamp((i/frames-start)/(stop-start)))
        rows.append(tuple(float(z) for z in dot.get_center()[:2]))
    transform.finish()
    return rows


def middle(points):
    return m.VGroup(*points).get_center()


def top(points):
    return float(m.VGroup(*points).get_top()[1])


def bottom(points):
    return float(m.VGroup(*points).get_bottom()[1])


def same(a,b):
    """A rigid copy must match both the contours AND the internal spacing."""
    if len(a)!=len(b) or not a:
        return False
    delta = a[0].get_center()-b[0].get_center()
    return all(outline(x)==outline(y) and np.linalg.norm(x.get_center()-y.get_center()-delta)<.002
               for x,y in zip(a,b))


def carries(a,b):
    """TeX raises a power slightly differently in a numerator. Keep both
    glyphs attached, interpolating that spacing on the same flight path."""
    if not a or len(a)!=len(b):
        return False
    delta=middle(a)-middle(b)
    return all(outline(x)==outline(y) and np.linalg.norm(x.get_center()-y.get_center()-delta)<.08
               for x,y in zip(a,b))


def named(formula, key):
    return [formula.obj[i] for i in formula.slots[key]]


def rule(g):
    """A dvisvgm rule is a single, horizontal, thin rectangular contour."""
    if g.height>.03 or g.width<.10:
        return False
    corners=np.unique(g.points[::4,:2].round(5), axis=0)
    return len(corners)==4 and all(len(np.unique(c))==2 for c in corners.T)


def resize_rules(frame, side, left, right, interval):
    """Keep a fraction rule visible while glyph advances change its length.

    When a fraction splits, partition the original bar into adjacent spans and
    slide their ends apart. Their total width equals the original at t=0.
    """
    before,after=([g for g in row if rule(g)] for row in (left,right))
    if not before or not after:
        return left,right

    def arrange(seq,lengths):
        if len(seq)==len(lengths):
            return [(g.get_center(),g.width) for g in seq]
        total=sum(g.width for g in lengths)
        g=seq[0]
        spans=[]
        x=g.get_left()
        for part in lengths:
            w=g.width*part.width/total
            spans.append((x+m.RIGHT*w/2,w))
            x=x+m.RIGHT*w
        return spans

    if len(before)!=len(after):
        if min(len(before),len(after))!=1 or np.ptp([g.get_center()[1] for g in before+after])>.04:
            return left,right
        single,many=(before,after) if len(before)==1 else (after,before)
        # Cancellation or adding a denominator leaves another fraction
        # intact. Do not stretch its bar through an adjacent operator.
        g=single[0]
        if any(abs(g.width-part.width)<.002 for part in many):
            closest=min(many,key=lambda part:(abs(g.width-part.width),abs(part.get_x()-g.get_x())))
            many[:]=[closest]
    divisor=max(before+after,key=lambda g:g.width)
    many=before if len(before)>len(after) else after
    for j,((p,s),(q,t)) in enumerate(zip(arrange(before,many),arrange(after,many))):
        frame.put(side+'bar'+str(j),[divisor],p,q,interval,width=(s/divisor.width,t/divisor.width))
    return [g for g in left if g not in before],[g for g in right if g not in after]



def background(a, b):
    """Coalesce adjacent unchanged glyphs only if they move rigidly together."""
    # A tie should close a group at the earliest possible place in the
    # result: v(t) → v(0)+ut keeps the closing ')' with v, not the final t.
    matcher = SequenceMatcher(None, list(map(outline,b)), list(map(outline,a)), autojunk=False)
    for op,k,l,i,j in matcher.get_opcodes():
        if op!='equal':
            yield a[i:j],b[k:l]
            continue
        while i<j:
            first, other = i,k
            delta = a[i].get_center()-b[k].get_center()
            i+=1
            k+=1
            while i<j and np.linalg.norm(a[i].get_center()-b[k].get_center()-delta)<.002:
                i+=1
                k+=1
            yield a[first:i],b[other:k]


def context(formula, keys):
    """Count matching context on each side, omitting all marked operands."""
    used = {i for key in keys for i in formula.slots.get(key,())}
    return [[outline(g) for i,g in enumerate(formula.obj)
             if i not in used and (i-formula.axis)*side>0] for side in (-1,1)]


def receiver(a, b, given, paths):
    # In "x=f(t); y=Ax → y=Af(t)", y=A… remains on the baseline.
    # Pick the receiving equation by unmarked context, never by looking for
    # an anonymous copy of x. Ties keep the current equation in place.
    src = {k for path in paths for k in path['from']}
    dest = context(b,{k for path in paths for k in path.get('to',[])})
    def score(line):
        return sum(block.size for x,y in zip(context(line,src),dest)
                   for block in SequenceMatcher(None,x,y,autojunk=False).get_matching_blocks())
    return (given,a) if score(given)>score(a) else (a,given)


class Frame:
    def __init__(self, seconds):
        self.n = round(seconds*FPS)
        self.tracks = []

    def put(self, name, glyphs, p, q, window=(.27,.73), arc=0., enter=None, leave=None,
            ink=0, end_ink=None, scale=False, width=None):
        src = p if p is not None else middle(glyphs)
        dst = q if q is not None else middle(glyphs)
        x,y = src[:2]
        dx,dy = (dst-src)[:2]
        motion = offsets(self.n, *window, round(arc,4))
        data = []
        for i,(amount,lift) in enumerate(motion):
            t = i/self.n
            strength = between(t,*enter) if enter else 1.
            if leave:
                strength *= 1-between(t,*leave)
            size = (.90+.10*strength) if scale else 1.
            sx = width[0]+(width[1]-width[0])*amount if width else size
            color = ink if end_ink is None else ink+(end_ink-ink)*between(t,.39,.61)
            data.append([round((x+dx*amount)*UNITS),round(-(y+dy*amount+lift)*UNITS),
                         round(sx*UNITS),round(size*UNITS),round(strength*UNITS),round(color*UNITS)])
        first, flattened = compact(data)
        self.tracks.append([name, outline(m.VGroup(*glyphs)), first, flattened])

    def stable(self, name, a, b, ink=0, end_ink=None, window=(.27,.73)):
        self.put(name,a,None,middle(b),window,ink=ink,end_ink=end_ink)

    def remove(self,name,items,ink=0,when=(.08,.28)):
        self.put(name,items,None,None,when,leave=when,ink=ink)

    def bring(self,name,items,ink=0,when=(.72,.92)):
        self.put(name,items,None,None,when,enter=when,ink=ink)

    def handoff(self,name,source,target,interval,ink=1):
        """Keep both readings attached to the same moving slot. The slot
        changes width at exactly the rate of its neighbours. Two different
        outlines pass above and below it, instead of blinking in place."""
        a,b=m.VGroup(*source),m.VGroup(*target)
        x,y=a.get_center()[:2]
        dx,dy=b.get_center()[:2]-a.get_center()[:2]
        clearance=(a.height+b.height)/2+.095
        # At a fraction bar there is only room on one side. Lift the
        # numerator outwards, then settle its replacement into that slot.
        level=y+dy/2
        outer=1 if level>.17 else -1 if level<-.17 else 0
        old,new=[],[]
        for i,(u,_) in enumerate(offsets(self.n,*interval,0)):
            width=a.width+(b.width-a.width)*u
            t=i/self.n
            center=x+dx*u,y+dy*u
            rise=between(t,.21,.79)
            prior=(outer*1.3*between(t,.17,.43)) if outer else rise
            post=outer*.21*(1-between(t,.43,.76)) if outer else rise-1
            for rows,obj,mix,opacity,tone in (
                    (old,a,prior,1-between(t,.49,.66),ink),
                    (new,b,post,between(t,.40 if outer else .34,.51),-ink)):
                ratio=min(1,width/max(.001,obj.width))
                rows.append([round(center[0]*UNITS),round(-(center[1]+clearance*mix)*UNITS),
                             max(1,round(ratio*UNITS)),max(1,round(ratio*UNITS)),
                             round(opacity*UNITS),tone*UNITS])
        for suffix,obj,rows in [('out',a,old),('in',b,new)]:
            self.tracks.append([name+suffix,outline(obj),*compact(rows)])

    def follow(self,name,left,right,interval,ink=1):
        """Carry ordered runs within one declared route (or one side of
        unmarked context). Never match between unrelated parts of a sum."""
        pairs=list(background(left,right))
        for j,(x,y) in enumerate(pairs):
            key=name+str(j)
            if same(x,y):
                self.stable(key,x,y,ink=ink,end_ink=-ink,window=interval)
            elif x and y:
                self.handoff(key,x,y,interval,ink)
            elif x:
                self.remove(key+'out',x,ink,when=(.20,.37))
            elif y:
                origin=middle(y)
                nudge=.036*(m.UP if origin[1]>.12 else m.DOWN)
                self.put(key+'in',y,origin+nudge,origin,(interval[1],.91),
                         enter=(interval[1],.89),ink=-ink)


@lru_cache(maxsize=4)
def literal(tex):
    return m.SingleStringMathTex(tex)


def split_sign(glyphs):
    if len(glyphs)>1 and any(same(glyphs[:1], [literal(c)[0]]) for c in ('+', '-')):
        return glyphs[:1], glyphs[1:]
    return [], glyphs


def preserve(frame, name, origins, targets, given, interval, upper, lower, ranks, axes):
    """Transport identity, even if a sign, a multiplier or an exponent changes.

    Match whole runs, never a single repeated letter somewhere inside a run.
    An occurrence cannot be borrowed from an unrelated part of the equation.
    The manuscript, not glyph matching, tells us which changes are related.
    """
    if len(origins)==2 and len(targets)==1:
        x,y=origins
        target=targets[0]
        if same(x,y) and len(target)==len(x)+1:
            # In 2x and x² keep x; let the other x join it and only then
            # reveal the new coefficient/exponent. Do not morph x into 2.
            for body,added in ((target[1:],target[:1]),(target[:-1],target[-1:])):
                if not same(x,body):
                    continue
                left,right=sorted((x,y),key=lambda z:np.linalg.norm(middle(z)-middle(body)))
                # Crossing from a denominator into a numerator requires a
                # separate multiply-through step, not a shortcut through a bar.
                if middle(right)[1]*middle(body)[1]<-.04:
                    continue
                sign=-1 if middle(body)[1]<-.21 else 1
                arc=sign*((top(right)-bottom(right))+.36)
                frame.put(name+'keep',left,None,middle(body),(.30,.67),ink=1,end_ink=-1)
                frame.put(name+'join',right,None,middle(body),(.18,.82),arc=arc,
                          leave=(.68,.81),ink=1,end_ink=-1)
                frame.bring(name+'count',added,ink=-1,when=(.74,.93))
                return True
        if given:
            # A second equality supplies the replacement. Carry the very
            # occurrence from that equality (even when brackets are added).
            for i,source in enumerate(origins):
                for body,extra in ((target,[]),(target[1:-1],target[:1]+target[-1:])):
                    if not same(source,body):
                        continue
                    replaced=origins[1-i]
                    frame.put(name+'replaced',replaced,None,middle(replaced)-.50*m.UP,interval,
                              ink=1,leave=(.43,.59))
                    above=middle(source)[1]>.45
                    frame.put(name+'insert',source,None,middle(body),(.18,.83),
                              arc=.70 if above else 0,ink=1,end_ink=-1)
                    if extra:
                        frame.bring(name+'brackets',extra,ink=-1,when=(.76,.92))
                    return True
    if len(origins)!=1 or len(targets)!=1:
        return False
    old,x=split_sign(origins[0])
    new,y=split_sign(targets[0])
    if not (old or new) or not same(x,y):
        return False
    start,end=middle(x),middle(y)
    arc=0
    dx,dy=(end-start)[:2]
    crosses=(start[0]-axes[0].get_center()[0])*(end[0]-axes[1].get_center()[0])<0
    if given and start[1]>.45:
        arc=.32
    elif abs(dx)>.54 or abs(dy)>.40 or crosses:
        sign=1 if dx<0 else -1
        level=upper-min(start[1],end[1]) if sign>0 else max(start[1],end[1])-lower
        arc=sign*(level+.5*(top(x)-bottom(x))+.30+.65*ranks[sign])
        ranks[sign]+=1
    frame.put(name+'signed',x,start,end,(.10,.90) if arc else interval,arc,
              ink=1,end_ink=-1)
    if old:
        frame.remove(name+'signOut',old,ink=1,when=(.09,.24))
    if new:
        frame.bring(name+'signIn',new,ink=-1,when=(.77,.91))
    return True



def automatic(a, b, given, move):
    """Plan one logical operation. Never guess a new algebraic intermediate."""
    paths = move['paths']
    if given:
        a,given = receiver(a,b,given,paths)
    cancel = any('cancel' in p for p in paths)
    frames = Frame(2.65 + (.48 if given else 0) + .35*(len(paths)-1)
                   + (.54 if cancel or any(len(p['from'])+len(p.get('to',[]))>2 for p in paths) else 0))
    # Centre the combined extents when a fixed equality is practical. Exchange
    # of the whole sides needs a moving equality so it does not shrink the view.
    la, lb = [item.obj[item.axis].get_center()[0] for item in (a,b)]
    if abs(la-lb)<1.6:
        anchor=(max(la+a.obj.width/2,lb+b.obj.width/2)-max(a.obj.width/2-la,b.obj.width/2-lb))/2
        a.obj.shift((anchor-la)*m.RIGHT)
        b.obj.shift((anchor-lb)*m.RIGHT)
    upper = max(top(a.obj),top(b.obj))
    lower = min(bottom(a.obj),bottom(b.obj))
    if given:
        given.obj.shift((upper+.40-bottom(given.obj))*m.UP)
        upper = top(given.obj)
    used = [set(),set(),set()]
    routes = []
    for i,path in enumerate(paths,1):
        origins,targets=[],[]
        for key in path['from']:
            j,source = (0,a) if key in a.slots else (2,given)
            used[j].update(source.slots[key])
            origins.append(named(source,key))
        for key in path.get('to',[]):
            used[1].update(b.slots[key])
            targets.append(named(b,key))
        routes.append(('r'+str(i),origins,targets,path.get('cancel')))

    def unmarked(obj,j,side):
        return [g for i,g in enumerate(obj.obj) if i not in used[j] and
                ((side=='L' and i<obj.axis) or (side=='R' and i>obj.axis))]
    exchange = any(not same(x,y) for _,xs,ys,_ in routes for x in xs for y in ys)
    interval=(.53,.85) if cancel else ((.35,.74) if exchange else (.29,.72))
    # Open a wide substitution slot while the short expression lifts
    # away. Its replacement should already be readable at the midpoint.
    if any(p.get('together') and len(xs)==len(ys)==1
           and m.VGroup(*ys[0]).width>1.35*m.VGroup(*xs[0]).width
           for (_,xs,ys,_),p in zip(routes,paths)):
        interval=(.17,.61)
    frames.stable('eq',[a.obj[a.axis]],[b.obj[b.axis]],window=interval)
    for name,xs,ys,_ in routes:
        if len(xs)==2 and len(ys)==1 and same(*xs) and (
                same(xs[0],ys[0][1:]) or same(xs[0],ys[0][:-1])) and not given:
            # Remove only the connector of the repeated pair. The next plus
            # sign still belongs to the following summand.
            indices=sorted([list(a.obj).index(g) for x in xs for g in x])
            if indices[len(xs[0])]-indices[len(xs[0])-1]==2:
                k=indices[len(xs[0])]-1
                if k not in used[0] and k!=a.axis:
                    frames.remove(name+'connector',[a.obj[k]],ink=1,when=(.14,.31))
                    used[0].add(k)
    for side in ('L','R'):
        old,new=resize_rules(frames,side,unmarked(a,0,side),unmarked(b,1,side),interval)
        if not new and same(old,[literal('0')[0]]):
            # Keep 0 as the reference while the first nonzero addend changes
            # sides. Release it as the travelling term reaches the new side.
            frames.remove(side+'zero',old,when=(.58,.68))
            continue
        frames.follow(side,old,new,interval,ink=0)
    if given:
        rest=[g for j,g in enumerate(given.obj) if j not in used[2]]
        if rest:
            frames.remove('premise',rest,when=(.30,.44))

    ranks = {1:0,-1:0}
    for (name,origins,targets,zero),path in zip(routes,paths):
        source = list(chain(*origins))
        target = list(chain(*targets))
        if zero:
            # Let 0 (sum) or 1 (ratio) be read in its own clearance lane
            # before the context closes the gap. Do not invent a new equation.
            val=literal(zero)
            start = np.array([middle(source)[0],lower-.46,0.])
            end = np.array([start[0],lower-.29,0.])
            frames.put(name+'unit',[val],start,end,(.12,.33),enter=(.12,.30),
                       leave=(.53,.73),ink=-1,scale=True)
            for j,g in enumerate(origins):
                frames.remove(name+'drop'+str(j),g,ink=1,when=(.34,.53))
            continue

        # An operation such as subtracting D from both sides duplicates
        # the *operand*, not its new signs. Keep the original D in place,
        # carry two more to their destinations and then attach the signs.
        if len(origins)==1 and len(targets)>1:
            signed=[split_sign(y) for y in targets]
            if any(s for s,_ in signed) and all(carries(origins[0],y) for _,y in signed):
                targets=[y for _,y in signed]
                for j,(s,_) in enumerate(signed):
                    if s:
                        frames.bring(name+'sign'+str(j),s,ink=-1,when=(.69,.84))
        if all(carries(x,y) for x in origins for y in targets):
            # For a split or merge, keep the nearest instance on the baseline.
            # Other instances travel, and are transparent at the shared end.
            pairs=[(x,y) for x in origins for y in targets]
            pairs.sort(key=lambda xy: np.linalg.norm(middle(xy[0])-middle(xy[1])))
            for j,(x,y) in enumerate(pairs):
                start,end=middle(x),middle(y)
                dx,dy=(end-start)[:2]
                arc=0
                crosses=(start[0]-a.obj[a.axis].get_x())*(end[0]-b.obj[b.axis].get_x())<0
                if j or crosses or abs(dx)>.89 or abs(dy)>.58 or (len(pairs)>1 and abs(dy)>.20 and abs(dx)>.20):
                    sign=1 if dx<0 else -1
                    if abs(end[1])>.21:
                        sign=1 if end[1]>0 else -1
                    elif abs(start[1])>.25 and not given:
                        sign=1 if start[1]>0 else -1
                    level=max(upper-min(start[1],end[1]),.28) if sign>0 else max(max(start[1],end[1])-lower,.28)
                    arc=sign*(level+.5*(top(x)-bottom(x))+.36+.62*ranks[sign])
                    ranks[sign]+=1
                pieces=[(x,y)] if same(x,y) else [([g],[h]) for g,h in zip(x,y)]
                for k,(a0,b0) in enumerate(pieces):
                    suffix='.'+str(k) if len(pieces)>1 else ''
                    frames.put(name+'pass'+str(j)+suffix,a0,None,middle(b0),(.13,.87) if arc else interval,arc,
                           enter=(.16,.26) if j and len(targets)>1 else None,
                           leave=(.74,.84) if j and len(origins)>1 else None,
                           ink=1,end_ink=-1)
            continue

        if preserve(frames,name,origins,targets,given,interval,upper,lower,ranks,(a.obj[a.axis],b.obj[b.axis])):
            continue

        # A constant can collect several *separated* terms. Do not shrink
        # their bounding rectangle across the terms left on the baseline.
        if len(origins)>1 and len(targets)==1 and len(target)==1 and all(g in a.obj for g in source):
            indices=[list(a.obj).index(g) for g in source]
            if max(indices)-min(indices)+1!=len(indices):
                peak=max(top(a.obj),top(b.obj))
                for j,x in enumerate(origins):
                    dest=middle(target)
                    arc=peak+.42+.86*j+.5*(top(x)-bottom(x))-min(dest[1],middle(x)[1])
                    frames.put(name+'fold'+str(j),x,None,dest,(.14,.82),arc,leave=(.48,.62),ink=1)
                frames.bring(name+'compact',target,ink=-1,when=(.40,.51))
                continue

        # The same expression can change on the inside (v(t) becomes
        # v(0)+ut, a transpose is removed, or a coefficient is introduced).
        # Move the common contours in order and open room for the new ones.
        def sides(items,formula):
            return {np.sign(g.get_x()-formula.obj[formula.axis].get_x()) for g in items}
        if len(sides(source,a))==1 and sides(source,a)==sides(target,b) and all(g in a.obj for g in source):
            if path.get('together'):
                frames.handoff(name,source,target,interval)
                continue
            if len(targets)==2 and bottom(targets[0])>0>top(targets[1]) and bottom(source)>0:
                frames.handoff(name,source,targets[0],interval)
                frames.bring(name+'factor',targets[1],ink=-1,when=(interval[1],.91))
                continue
            source,target=resize_rules(frames,name,source,target,interval)
            frames.follow(name+'flow',source,target,interval)
            continue

        # For a replacement, present both readings before releasing the old
        # one. The arriving group keeps the exact typeset layout at all times.
        # Bring numerators in over the fraction, never through the denominator.
        # A shared offset keeps the typeset order of a split expression.
        for j,x in enumerate(origins):
            frames.put(name+'out'+str(j),x,None,None,leave=(.26,.42),ink=1)
        for j,y in enumerate(targets):
            above = not given and middle(y)[1]>.21
            depth = bottom(b.obj)-upper-.36 if above else top(b.obj)-lower+.36
            frames.put(name+'in'+str(j),y,middle(y)-depth*m.UP,None,(.46,.87),
                       enter=(.10,.30),ink=-1)
    return [{'n':frames.n,'caption':'','tracks':frames.tracks}]

