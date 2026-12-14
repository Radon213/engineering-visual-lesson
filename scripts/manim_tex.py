"""Manim-only typesetting for the portable motion compiler. Cairo, x right, y up."""
from __future__ import annotations
import re
import manim as m
import numpy as np

from manuscript import require
from motion_data import FPS

UNITS = 1000
SHAPES: list[str] = []
BOXES: list[tuple] = []
# Explicitly exclude commands which can invoke TeX I/O, definitions, raw
# specials, expansion or external packages. This is a maths subset, not a
# general-purpose untrusted-TeX sandbox. Only compile reviewed local sources.
SAFE = set("""
alpha beta gamma delta epsilon varepsilon zeta eta theta vartheta iota kappa
lambda mu nu xi pi varpi rho varrho sigma varsigma tau upsilon phi varphi
chi psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
frac dfrac tfrac sqrt binom dot ddot hat widehat bar overline vec tilde
left right big Big bigg Bigg bigl bigr Bigl Bigr lvert rvert vert lVert rVert
langle rangle lbrace rbrace partial nabla infty int iint oint sum prod lim
ln log lg exp sin cos tan cot sec csc arcsin arccos arctan sinh cosh tanh
arg operatorname min max sup inf det dim ker tr mod bmod pmod gcd
mathrm mathit mathbf mathsf mathrm mathcal mathbb mathscr boldsymbol text
underbrace overbrace times cdot ast circ star bullet pm mp div cdots ldots
le leq ge geq ne neq equiv approx sim simeq cong propto perp mid to rightarrow
longrightarrow implies Rightarrow Leftrightarrow implies iff leftarrow mapsto
prime in notin forall exists subset subseteq setminus cap cup emptyset ell
quad qquad limits nolimits displaystyle textstyle scriptstyle mathop mathrm
""".split()) - {'tr'}
TAG = re.compile(r'\\pick\{([a-zA-Z][a-zA-Z0-9_-]*)\}\{')
EVENT = re.compile(TAG.pattern + r'|\\[{}]|[{}]')


def safe(tex):
    require(isinstance(tex,str) and 0<len(tex)<=2048 and '^^' not in tex, 'Manim 수식 길이·문자 확인')
    plain = re.sub(r'\\(?:[A-Za-z]+|[ ,:;!|{}])', '', tex)
    require(re.fullmatch(r"[a-zA-Z0-9 _^{}.,()'\[\]+*/=|<>:!?;-]*", plain),
            'Manim 지원 범위 밖의 수식 문자 '+tex[:90])
    for token in re.findall(r'\\([A-Za-z]+)', tex):
        require(token in SAFE, 'Manim 지원 범위 밖의 수식 명령 \\' + token)
    depth = 0
    for t in re.findall(r'\\[{}]|[{}]',tex):
        depth += int(t=='{')-int(t=='}')
        require(0<=depth<=48, 'Manim 중괄호 확인')
    require(depth==0, 'Manim 중괄호 확인')
    return tex


def expand(tex, symbols):
    def sub(match):
        atom = safe(symbols[match[1]][0])
        if match.start() and tex[match.start()-1] in '_^':
            return '{'+atom+'}'
        return atom + (' ' if re.search(r'\\[A-Za-z]+$',atom) else '')
    return re.sub(r'@([a-zA-Z][a-zA-Z0-9]*)', sub, re.sub(r'\\evcut\b',' ',tex))


def tagged(tex, symbols, prefix='occ'):
    """Insert our own dvisvgm groups after parsing nested occurrence marks.

    IDs never enter raw specials. Group boundaries are transparent to TeX
    operator spacing, fraction bars and script styles.
    """
    value = expand(tex,symbols)
    out, bare, ids, stack = [], [], {}, []
    last = 0
    for match in EVENT.finditer(value):
        s = value[last:match.start()]
        out.append(s)
        bare.append(s)
        last = match.end()
        if match[1]:
            key = prefix+str(len(ids))
            stack.append(key)
            ids[match[1]] = key
            bare.append(" ")
            out.append(r'\special{dvisvgm:raw <g id="'+key+'">}')
        elif match[0]=='}' and stack and stack.pop():
            bare.append(" ")
            out.append(r'\special{dvisvgm:raw </g>}')
        else:
            if match[0]=='{':
                stack.append(None)
            out.append(match[0])
            bare.append(match[0])
    out.append(value[last:])
    bare.append(value[last:])
    return ''.join(out), safe(''.join(bare)), ids


def written(pair,symbols):
    return '='.join(tagged(s,symbols)[1] for s in pair)


def group(key):
    return r'\special{dvisvgm:raw <g id="'+key+'">}'


def close():
    return r'\special{dvisvgm:raw </g>}'


class Formula:
    """A whole TeX equation, one VGroup per author-specified occurrence."""
    def __init__(self, pair, symbols):
        left, lhs, a = tagged(pair[0],symbols,'lhs')
        right, rhs, b = tagged(pair[1],symbols,'rhs')
        self.tex = lhs + '=' + rhs
        ids = {**a,**b}
        self.obj = obj = m.SingleStringMathTex(left+group('axis')+'='+close()+right)
        axes = obj.id_to_vgroup_dict['axis']
        obj.shift(-axes.get_center()[1]*m.UP)
        self.axis = list(obj).index(axes[0])
        self.slots = {k: tuple(list(obj).index(p) for p in obj.id_to_vgroup_dict[v])
                      for k,v in ids.items()}
        require(all(self.slots.values()),'Manim에서 빈 부분식이 있습니다. '+self.tex)

def clamp(x):
    return min(1., max(0., x))


def ease(x):
    return float(m.rate_functions.smootherstep(clamp(x)))


def between(t, start, end):
    return ease((t-start) / (end-start))


def outline(obj):
    """An SVG path in local units, converted from Manim's cubic Bézier curves."""
    center = obj.get_center()
    out = []
    def xy(p):
        return f'{round((p[0]-center[0])*UNITS*10)/10:g},{round((center[1]-p[1])*UNITS*10)/10:g}'
    for sub in obj.family_members_with_points():
        for contour in sub.get_subpaths():
            out.append('M' + xy(contour[0]))
            for _, c1, c2, p in contour.reshape(-1, 4, 3):
                out.append('C' + ' '.join(map(xy, (c1, c2, p))))
            out.append('Z')
    path = ''.join(out)
    if path not in SHAPES:
        SHAPES.append(path)
        BOXES.append((float(obj.width*UNITS/2),float(obj.height*UNITS/2)))
    return SHAPES.index(path)


def flight(height, distance):
    """Parameterise a curved flight by length, then let Manim ease along it.

    Moving an equal fraction in x and in arc phase would make a long formula
    shoot through the middle. Travel vertically first to clear nearby strokes.
    """
    if not height:
        return m.utils.paths.straight_path()
    phase = np.linspace(0., 1., 401)
    horizontal = phase - .90*np.sin(2*np.pi*phase)/(2*np.pi)
    vertical = height*np.sin(np.pi*phase)
    speed = np.hypot(distance*np.diff(horizontal), np.diff(vertical))
    length = np.r_[0., np.cumsum(speed)]
    length /= length[-1]
    def path(a, b, t):
        u = np.interp(t, length, horizontal)
        return a + (b-a)*u + m.UP*np.interp(t, length, vertical)
    return path


def compact(rows):
    # Keep the two ends of a hold. A completely fixed object requires only one row.
    a = 0
    while a+1 < len(rows) and rows[a] == rows[a+1]:
        a += 1
    b = len(rows)-1
    if a == b:
        return [0, rows[0]]
    while b-1 > a and rows[b-1] == rows[b]:
        b -= 1
    return [a, [v for row in rows[a:b+1] for v in row]]


