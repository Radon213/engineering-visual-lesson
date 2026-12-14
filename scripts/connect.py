"""Optional authoring shorthand for the public v2 JSON format. No build hooks."""
import re
from connections import INK
from scene import Drawing, mode, scene, q
from sweep import Sweep, follow

def term(tex, word, observation, line, meaning, name='', tone='ink'):
    """Give the term one local name, reused in text and in the drawing."""
    if name and tone not in INK:
        raise ValueError('연결 항에는 표식 이름과 색을 함께 줍니다.')
    return (name, dict(tex=tex, note=word, tone=tone, explain=[observation,line,meaning]))

class View(Drawing):
    def __init__(self, terms):
        super().__init__()
        self.terms=terms

    def prop(self,key,x,y,size=36,*,pin=(36,36),name=""):
        """Place a built-in object by its centre, or align a point in the 72×72 tile."""
        self.add("prop",name,q(x-pin[0]*size/72),q(y-pin[1]*size/72),q(size),key)

    def caption(self,tag,x,y,anchor='middle',size=15):
        part=self.terms[tag]
        self.label(x,y,part['note'],INK[part['tone']][0],anchor,size,tag+'-label')

def passage(title, text, parts, *, height, fixed, control, cases, draw,
            start=0, film=None, equation=None, sync=None, sweep=None):
    """Write each linked term once. Use [name] to insert its Korean name and
    formula. draw(view,case) draws the named geometry and calls view.caption.
    Each case is (parameter, short control label, observation, alternative).
    """
    links={}
    terms={}
    pieces=[]
    for part in parts:
        if isinstance(part,str):
            pieces.append(dict(tex=part,op=True))
            continue
        tag,piece=part
        pieces.append(piece)
        if not tag:
            continue
        if tag in links:
            raise ValueError('중복된 연결 이름 '+tag)
        links[tag]=piece['note']
        terms[tag]=piece
        text=text.replace('['+tag+']',piece['note']+' $'+piece['tex']+'$')
    if re.search(r'\[[a-z][-a-z0-9]*\]',text):
        raise ValueError('연결할 항을 찾지 못했습니다. '+text)
    frames=[]
    for parameter,value,note,alt in cases:
        view=View(terms)
        draw(view,parameter)
        frames.append(view.state(value,note,alt))
    states=mode(title,frames,[(f['value'],i) for i,f in enumerate(frames)])
    out=[dict(type='p',text=text,links=links),
         scene(title,fixed,height,control,[states],start),
         dict(type='equation',title=equation or title,parts=pieces)]
    if sweep is not None:
        def sample(v):
            view=View(terms)
            draw(view,v)
            return view.marks
        out[1]['sweep']=sweep.build(cases,frames,sample)
    if sync is not None:
        out[0]['sync']=sync
    if film is not None:
        out.append(film)
    return out
