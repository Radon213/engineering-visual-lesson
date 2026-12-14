"""Optional choreography for selected transitions with multiple readable beats."""
import re
import manim as m
import numpy as np

from manuscript import number, require
from manim_tex import FPS, UNITS, clamp, between, compact, ease, flight, outline, safe, written

COLORS = {'blue': 1, 'warm': -1}


class Equation:
    """The left part of each a:b pair is the semantic ID, not a match by text."""
    def __init__(self, spec, atoms, anchor=None):
        parts = {}
        for word in spec.split():
            key, _, val = word.partition(':')
            if key in parts:
                raise ValueError(f'Duplicate occurrence {key}')
            require(re.fullmatch('[a-zA-Z][a-zA-Z0-9_.-]*',key), '잘못된 동작 ID '+key)
            parts[key] = safe(atoms.get(val or key, val or key))
        require(parts.get('eq')=='=' and len(parts)<=180,'eq에 등호를 넣으세요.')
        tex = m.MathTex(*parts.values())
        require(len(tex)==len(parts),'나눌 수 없는 TeX 조각 '+spec)
        eq = tex[list(parts).index('eq')].get_center()
        tex.shift(np.array([0 if anchor is None else anchor-eq[0], -eq[1], 0]))
        self.tex = ' '.join(parts.values())
        self.bounds = (tex.get_left()[0], tex.get_right()[0])
        self.tokens = {}
        self.outlines = {}
        for (key, val), part in zip(parts.items(), tex):
            if val in ('+', '-'):
                # Both signs share their horizontal bar. Add/remove just the stem.
                dash = m.MathTex('-')[0].move_to(part)
                self.tokens[key] = ('-', dash)
                if val == '+':
                    self.tokens[key+'!'] = ('|', dash.copy().rotate(m.PI/2))
            else:
                self.tokens[key] = (val, part)
        require(max(abs(x) for x in self.bounds)<20,'수식을 짧게 나누세요. '+self.tex)

    def exponent(self, key, base, power):
        """Keep the exponent when unwinding a power, e.g. ln(e^a) → a.

        Typeset the whole expression first. Split the glyphs at the measured
        superscript, keeping one full-size outline through every beat. Changing
        TeX's script font directly into its text font breaks a reverse seek.
        """
        if key not in self.tokens:
            return
        require(base != power and all(isinstance(k,str) and re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_.-]*',k)
                                      and k not in self.tokens for k in (base,power)), '밑과 지수의 새 ID 확인')
        tex, part = self.tokens[key]
        result = re.fullmatch(r'([a-zA-Z0-9)])\^(?:\{(.+)\}|([a-zA-Z0-9]))',tex)
        require(result and len(part)>1, '밑 한 글자와 지수를 쓰세요. 긴 지수는 중괄호로 묶으세요.')
        exponent = result[2] or result[3]
        normal = m.MathTex(safe(exponent))[0]
        require(len(normal)==len(part)-1, '지수의 글리프 수가 다릅니다.')
        raised = m.VGroup(*list(part)[1:])
        self.outlines[power] = normal
        self.tokens.pop(key)
        self.tokens[base] = (result[1],part[0])
        self.tokens[power] = (exponent,raised)

    def extract(self, key, child, tex, occurrence):
        """Carry a printed part of a larger glyph group, e.g. K in a dotted K.
        Reuse the actual typeset curves. Never infer a mathematical identity
        from matching letters or rebuild a fraction with a different layout.
        """
        if key not in self.tokens:
            return
        require(isinstance(child,str) and re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_.-]*',child)
                and child not in self.tokens,'꺼낼 항의 새 ID를 확인하세요.')
        require(type(occurrence) is int and occurrence>0,'꺼낼 항의 등장 순서는 1부터 셉니다.')
        value,part = self.tokens[key]
        sample = m.MathTex(safe(tex))[0]
        def matches(i):
            delta = part[i].get_center() - sample[0].get_center()
            for j,glyph in enumerate(sample):
                a,b = part[i+j].get_all_points(),glyph.get_all_points()
                if a.shape!=b.shape or not np.allclose(a,b+delta,rtol=0,atol=.0005):
                    return False
            return True
        n = len(sample)
        candidates = [i for i in range(len(part)-n+1) if matches(i)]
        require(0<n<len(part) and occurrence<=len(candidates),
                '같은 조판의 부분식을 찾을 수 없습니다. '+key+' / '+tex)
        i = candidates[occurrence-1]
        self.tokens[child] = (tex,m.VGroup(*list(part)[i:i+n]))
        self.tokens[key] = (value,m.VGroup(*(list(part)[:i]+list(part)[i+n:])))


def choreograph(a, b, seconds, *, blue='', warm='', flight_groups=(), copies=None,
                collect=None, enter=(.44, .76), leave=(.24, .51), timing=(.21, .78),
                exchange=(), role_change=''):
    """Evaluate Manim Transform objects at 60 Hz. Every seek is a pure lookup."""
    copies, collect = dict(copies or {}), dict(collect or {})
    # The horizontal and vertical strokes of a copied plus travel together.
    for mapping in (copies, collect):
        for src,dst in list(mapping.items()):
            if src+'!' in (a.tokens|b.tokens) and dst+'!' in (a.tokens|b.tokens):
                mapping[src+'!']=dst+'!'

    frames = round(FPS*seconds)
    for k, old in copies.items():
        require(old in a.tokens and k not in a.tokens and k in b.tokens,'분배의 출발·도착 ID 확인 '+k)
    for k, new in collect.items():
        require(k in a.tokens and k not in b.tokens and new in b.tokens, '인수 묶기의 출발·도착 ID 확인 '+k)
    def interval(x, y):
        require(number(x) and number(y) and 0<=x<y<=1, '동작 시간은 0 이상 1 이하의 증가하는 두 수입니다.')
    for pair in (timing,enter,leave):
        interval(*pair)
    motions = {}
    for names, t0, t1, h in flight_groups:
        interval(t0,t1)
        require(number(h) and abs(h)<=8, '경로 높이 확인')
        for key in names.split():
            require(key in a.tokens or key in b.tokens, '경로에 없는 항 '+key)
            motions[key] = (t0, t1, h)
    require(not set(blue.split()).intersection(warm.split()), '같은 항에 두 색을 지정했습니다.')
    colors = {w:COLORS[k] for k,ws in [('blue', blue), ('warm', warm)] for w in ws.split()}
    for name in colors:
        require(name in a.tokens or name in b.tokens, '색을 지정할 항 확인 '+name)
    # Show a replacement directly under what it means. The source lifts away
    # only after the entire replacement can be read. Never swap two paths in place.
    out, incoming = set(), {}
    numerator, above = {}, set()
    for source, target in exchange:
        members, arrivals = source.split(), target.split()
        require(members and arrivals and all(k in a.tokens and k not in b.tokens and k not in out for k in members)
                and all(k in b.tokens and k not in a.tokens and k not in incoming for k in arrivals),
                '대입으로 바꿀 두 항은 서로 다른 고유 이름을 쓰세요.')
        out.update(members)
        items = [a.tokens[k][1] for k in members]
        x = (min(item.get_left()[0] for item in items)
             + max(item.get_right()[0] for item in items))/2
        # Preserve the offsets of signs, accents and subscripts in a group.
        group = m.VGroup(*(b.tokens[k][1] for k in arrivals))
        centre = group.get_center()
        if len(arrivals)>1:
            # Open the gap above this line first, then lift as one block.
            x = centre[0]
        # A replacement in a numerator must never cross the fraction bar
        # or appear to have come from the denominator.
        if any(tex=='fraction-rule' and bar.get_left()[0] < x < bar.get_right()[0]
               and all(g.get_bottom()[1] > bar.get_top()[1] for g in items)
               for tex,bar in a.tokens.values()):
            y = max(g.get_top()[1] for g in items)+.18+group.height/2
            numerator.update(dict.fromkeys(members,x))
            above.update(arrivals)
        else:
            y = min(-.69, min(g.get_bottom()[1] for _,g in a.tokens.values())-.16-group.height/2)
        lane = np.array([x,y,0])
        for key in arrivals:
            incoming[key] = lane + b.tokens[key][1].get_center() - centre
    def spacing(tex):
        return re.sub(r'\\[ ,:;!]', '', tex).strip()
    changes=set(role_change.split())
    require(changes<=colors.keys(), '부호가 변할 항에는 출발색을 지정하세요.')
    rows = []
    for key in dict.fromkeys([*a.tokens, *b.tokens]):
        base = key.removesuffix('!')
        before = a.tokens.get(copies.get(key, key))
        after = b.tokens.get(collect.get(key, key))
        start, stop, height = motions.get(base, (*timing, 0))
        src = (before or after)[1]
        dst = (after or before)[1]
        template = a.outlines.get(key, b.outlines.get(key))
        if before and after:
            require(spacing(before[0])==spacing(after[0]), '다른 모양은 새 ID를 붙여 대입하세요. '+key)
        if before and after and template is None:
            require(max(abs(src.width-dst.width), abs(src.height-dst.height))<.0005, '다른 크기의 항 '+key)
            # Reuse the actual arriving glyph at the next beat. TeX may
            # quantize a translated part one subpixel differently in context.
            arrived=src.copy().move_to(dst)
            apts,bpts=arrived.get_all_points(),dst.get_all_points()
            require(apts.shape==bpts.shape and np.allclose(apts,bpts,rtol=0,atol=.0005),
                    '동일한 ID의 윤곽선이 달라졌습니다. '+key)
            if key not in collect:
                b.tokens[key]=(after[0],arrived)
        stem = key.endswith('!') and base in a.tokens and base in b.tokens and not (before and after)
        if stem:
            # The plus sign is not cross-faded with a wholly different glyph.
            src = src.copy().move_to(a.tokens[base][1])
            dst = dst.copy().move_to(b.tokens[base][1])
        if base in out:
            start, stop = .33, .68
            if base in numerator:
                dst = src.copy().shift(.12*m.UP+.35*(numerator[base]-src.get_center()[0])*m.RIGHT)
            else:
                dst = src.copy().shift(.64*m.UP)
        if base in incoming:
            start, stop = (.55, .9) if base in above else (.43, .84)
            src = dst.copy().shift(incoming[base]-b.tokens[base][1].get_center())
        if template is not None:
            factors = [(g.width/template.width,g.height/template.height) for g in (src,dst)]
        obj = src.copy()
        distance = abs(dst.get_center()[0]-src.get_center()[0])
        transform = m.Transform(obj, src.copy().move_to(dst),
                                path_func=flight(height, distance), rate_func=m.rate_functions.ease_in_out_sine)
        transform.begin()
        samples = []
        for frame in range(frames+1):
            t = frame/frames
            u = clamp((t-start)/(stop-start))
            transform.interpolate(u)
            x, y = obj.get_center()[:2]
            alpha, scale, sy = 1., 1., 1.
            if base in out:
                alpha = 1-between(t,.37,.66)
                if base in numerator:
                    scale = .65+.35*alpha
            elif base in incoming:
                alpha = between(t,.075,.285)
                scale = .83+.17*ease(u)
            elif stem:
                ratio = between(u, .34, .66)
                sy = ratio if after else 1-ratio
                alpha = min(1, sy*6)
            elif key in copies:
                alpha = between(u, 0, .14)
            elif key in collect:
                alpha = 1-between(u, .82, 1)
            elif not before:
                alpha = between(t, *enter)
                scale = .91+.09*alpha
            elif not after:
                alpha = 1-between(t, *leave)
                scale = .91+.09*alpha
            ink = colors.get(base, 0)
            if base in changes:
                ink *= 1-2*between(u, .35, .65)
            sx,sy=scale,sy*scale
            if template is not None:
                t0,t1=factors
                sx,sy=(p+(q-p)*ease(u) for p,q in zip(t0,t1))
            samples.append([round(x*UNITS), round(-y*UNITS), round(sx*UNITS),
                            round(sy*UNITS), round(alpha*UNITS), round(ink*UNITS)])
        transform.finish()
        start_frame, data = compact(samples)
        rows.append([key, outline(template if template is not None else src), start_frame, data])
    return {'n': frames, 'tracks': rows}



def wrap_equations(lines, split):
    """Keep a shared prefix above a long operation, without scaling its terms."""
    key, height = split
    require(isinstance(key,str) and number(height) and .7<=height<=6, '줄바꿈 항과 줄 간격 확인')
    # Layout changes between semantic beats would break continuity. Arrange
    # every version of the equation before computing any of its trajectories.
    width = 0.
    for line in lines:
        ids = list(line.tokens)
        require(key in ids and ids.index(key)>ids.index('eq') and not key.endswith('!'),
                '모든 식의 우변에서 같은 곳에 줄을 나누세요.')
        cut = ids.index(key)
        top = m.VGroup(*(line.tokens[k][1] for k in ids[:cut]))
        body = m.VGroup(*(line.tokens[k][1] for k in ids[cut:]))
        top.shift(height*m.UP-top.get_left()[0]*m.RIGHT)
        body.shift((.33-body.get_left()[0])*m.RIGHT)
        width = max(width,top.get_right()[0],body.get_right()[0])
    for line in lines:
        for _,part in line.tokens.values():
            part.shift(-width/2*m.RIGHT)


def direct(script, atoms, left, move, symbols):
    """Validate both outer equations against the author's single source."""
    require(set(script)<={'start','anchor','beats','wrap','exponents','extract','bars'} and 0<len(script['beats'])<=12, '연출 필드·동작 수 확인')
    require('given' not in move, '함께 쓰는 식은 자동 연출로 확인하세요.')
    eq = Equation(script['start'],atoms,script.get('anchor'))
    def verify(a,b):
        require(''.join(a.split())==''.join(b.split()), f'원고와 연출의 식이 다릅니다. {a} ≠ {b}')
    verify(written(left,symbols),eq.tex)
    lines=[eq]+[Equation(spec['to'],atoms,spec.get('anchor')) for spec in script['beats']]
    verify(written(move['next'],symbols),lines[-1].tex)
    if 'wrap' in script:
        require('anchor' not in script and not any('anchor' in s for s in script['beats']),
                '줄바꿈과 수평 고정을 함께 쓸 수 없습니다.')
        wrap_equations(lines,script['wrap'])
    for key,base,power in script.get('exponents',[]):
        require(any(key in line.tokens for line in lines), '지수를 꺼낼 항을 찾을 수 없습니다.')
        for line in lines:
            line.exponent(key,base,power)
    for key,child,tex,occurrence in script.get('extract',[]):
        require(any(key in line.tokens for line in lines), '부분식을 꺼낼 항을 찾을 수 없습니다.')
        for line in lines:
            line.extract(key,child,tex,occurrence)
    # Only the rule is left after the author has identified *all* numerator
    # and denominator pieces. Keep one stretched rule, including at beat joins.
    for name,keys in script.get('bars',{}).items():
        require(re.fullmatch(r'[a-zA-Z][a-zA-Z0-9_.-]*',name) and
                isinstance(keys,list) and len(keys)>=2 and len(set(keys))==len(keys),
                '분수선 ID와 연결할 분수 목록을 확인하세요.')
        rules = []
        found = set()
        for line in lines:
            present = line.tokens.keys() & set(keys)
            require(len(present)<=1 and name not in line.tokens,'한 줄에 같은 분수선을 두 번 지정했습니다.')
            if not present:
                continue
            key = present.pop()
            found.add(key)
            tex,part = line.tokens.pop(key)
            require(tex.startswith((r'\dfrac{',r'\frac{',r'\tfrac{')) and len(part)==1
                    and part.width>5*part.height>0,'분자·분모를 모두 분리한 분수선만 연결하세요.')
            rules.append((line, part))
        require(found==set(keys),'분수선을 찾을 수 없습니다.')
        # Stored scale components are in [0, 1]. Use the widest rule as the
        # reference even if the newly expanded numerator occurs at the end.
        reference = max((part for _,part in rules),key=lambda part:part.width)
        for line,part in rules:
            probe = reference.copy().stretch_to_fit_width(part.width).move_to(part)
            a,b = probe.get_all_points(),part.get_all_points()
            require(a.shape==b.shape and np.allclose(a,b,rtol=0,atol=.0005),'분수선의 윤곽이 다릅니다.')
            line.tokens[name] = ('fraction-rule',part)
            line.outlines[name] = reference
    beats = []
    for spec,dest in zip(script['beats'],lines[1:]):
        s = dict(spec)
        del s['to']
        s.pop('anchor',None)
        seconds = s.pop('seconds')
        require(number(seconds) and .4<=seconds<=15,'동작은 0.4초에서 15초로 정하세요.')
        caption = s.pop('caption','')
        beat = choreograph(eq,dest,seconds,**s)
        beat['caption'] = caption
        beats.append(beat)
        eq = dest
    return beats
