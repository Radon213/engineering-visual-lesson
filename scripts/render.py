#!/usr/bin/env python3
"""Turn a lesson manuscript into one offline HTML file."""
import argparse
import json
import math
import re
from pathlib import Path

def validate(data):
    def need(condition, message):
        if not condition:
            raise ValueError(message)
    for key in ('course', 'section', 'intro', 'source', 'hero'):
        need(isinstance(data.get(key), str) and data[key], key)
    need(isinstance(data.get('heading'), list) and data['heading'] and all(isinstance(v,str) for v in data['heading']), 'heading')
    symbols = data['symbols']
    for key, item in symbols.items():
        need(re.fullmatch(r'[A-Za-z][A-Za-z0-9]*', key) and isinstance(item,list) and len(item)>=3 and all(isinstance(v,str) for v in item), 'symbol '+key)
    for label,url in data.get('related',[]):
        need(isinstance(label,str) and isinstance(url,str) and (url.startswith('#') or re.fullmatch(r'[\w./-]+\.html(#[\w-]+)?',url)), 'related link')
    concepts = data.get('concepts', {})
    need(isinstance(concepts, dict) and all(isinstance(k,str) and k.strip() and isinstance(v,str) and v.strip() for k,v in concepts.items()), 'concepts')
    figures = data['figures']
    need(data['hero'] in figures, 'hero figure')
    for key, fig in figures.items():
        need(all(isinstance(fig.get(k),str) and fig[k] for k in ('title','description')), key+' caption')
        need(len(fig['axes'])==2 and all(isinstance(a,str) for a in fig['axes']), key+' axes')
        pts = fig['points']
        need(len(pts)>=2 and all(len(p)==2 and all(isinstance(n,(int,float)) and math.isfinite(n) for n in p) for p in pts), key+' points')
        need(all(a[0]<b[0] for a,b in zip(pts,pts[1:])), key+' increasing x')
        need(isinstance(fig.get('start',0),int) and 0<=fig.get('start',0)<len(pts), key+' start')
    def check_tokens(content):
        for key in re.findall(r'@([A-Za-z][A-Za-z0-9]*)',content):
            need(key in symbols, 'unknown symbol @'+key)
    def check_derivation(block):
        steps = block['steps']
        need(isinstance(steps,list) and len(steps)>=2 and block.get('title'), 'derivation title and steps')
        if 'readingSteps' in block:
            indices = block['readingSteps']
            need(isinstance(indices,list) and indices and all(type(i) is int and 0<=i<len(steps) for i in indices) and indices==sorted(set(indices)), 'readingSteps must list increasing step indices')
        previous = set()
        for step in steps:
            for field in ('title','caption'):
                need(isinstance(step.get(field),str) and step[field], 'step '+field)
                check_tokens(step[field])
            if 'readingCaption' in step:
                need(isinstance(step['readingCaption'],str) and step['readingCaption'], 'readingCaption')
                check_tokens(step['readingCaption'])
            ids = set()
            for term in step['terms']:
                key = term['id']
                need(isinstance(key,str) and key and key not in ids, 'unique term id')
                ids.add(key)
                for field in ('tex','number') if 'number' in term else ('tex',):
                    need(isinstance(term.get(field),str) and term[field], 'term '+field)
                    check_tokens(term[field])
                need(term.get('tone','ink') in ('ink','quiet','input','pair'), 'term tone')
                sources = term.get('from',[])
                need(isinstance(sources,list) and all(i in previous for i in sources), 'from must refer to the previous step')
            need(ids, 'step terms')
            previous = ids
            if 'plot' in step:
                fig = step['plot']
                need(all(isinstance(fig.get(k),(int,float)) and math.isfinite(fig[k]) for k in ('p','limit')) and fig['limit']>0, 'quadratic minimum plot')
    def check(blocks):
        need(isinstance(blocks,list) and blocks, 'blocks')
        for b in blocks:
            t=b['type']
            if t in ('lead','p','h3','ref'): check_tokens(b['text'])
            elif t=='derivation': check_derivation(b)
            elif t=='answer': check(b['blocks'])
            elif t=='drawer':
                need(bool(b['title']),'drawer title')
                check(b['blocks'])
            elif t=='formula':
                need(b['lines'] and b['why'],'formula lines and why')
                for line in b['lines']: check_tokens(line)
            elif t=='question':
                opts=b['options']
                need(b['title'] and len(opts)>=2 and len(opts)==len(b['feedback']) and 0<=b['correct']<len(opts),'question and feedback')
            elif t=='visual': need(b['name'] in figures,'unknown figure '+b['name'])
            else: raise ValueError('unknown block '+t)
    ids=[s['id'] for s in data['scenes']]
    need(ids and len(ids)==len(set(ids)) and all(re.fullmatch('[a-z][a-z0-9-]*',i) for i in ids),'unique scene ids')
    for scene in data['scenes']:
        need(bool(scene['title']),'scene title')
        check(scene['blocks'])

def main():
    import sys
    sys.dont_write_bytecode = True
    import manuscript
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manuscript',type=Path)
    parser.add_argument('output',type=Path,nargs='?')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--check',action='store_true',help='Validate only, never write')
    modes.add_argument('--focus',action='store_true',help='Check inline math, index notation and precision labels in a new v2 lesson')
    modes.add_argument('--proof',action='store_true',help='Show the v2 reading path with optional explanations closed')
    modes.add_argument('--review',action='store_true',help='Compare figure conditions and answer checks with the manuscript')
    args = parser.parse_args()
    if (args.check or args.proof or args.review or args.focus) == bool(args.output):
        parser.error('출력 HTML 파일, --check, --focus, --proof, --review 중 하나를 지정하세요')
    try:
        data=manuscript.load(args.manuscript)
        if 'version' in data:
            data=manuscript.validate(data,args.manuscript.resolve().parent)
            asset='editorial.html'
            print('v2 · 장면',len(data['sections']),'· 확인 문제',len(data['checks']))
        else:
            data.setdefault('related',[])
            data.setdefault('theme','advanced')
            validate(data)
            asset='reader.html'
            print('v1 · 기존 원고')
        if args.focus:
            if asset!='editorial.html':
                parser.error('--focus는 원고 v2 전용입니다.')
            dense=list(manuscript.first_pass(data))
            notation=list(manuscript.notation_checks(data))
            for line in manuscript.focus_notes(data):
                print(line)
            if dense:
                print('처음 읽을 때 식이 몰립니다. 전개식은 그대로 두고, 설명에는 무엇을 왜 바꾸는지 적으세요. 아래 ▢는 해설 속 수식입니다.')
                print(*dense,sep='\n')
            if notation:
                print(*notation,sep='\n')
            if dense or notation:
                raise SystemExit(1)
            print('도입·본문·전개 해설의 인라인 수식 분량 통과 · 표기 검사 통과 · 그림 조건과 계산의 일치는 저자가 직접 판정합니다.')
            return
        if args.proof or args.review:
            if asset!='editorial.html':
                parser.error('--proof와 --review는 원고 v2 전용입니다.')
            if args.review:
                print('검산 기록 대조' if 'review' in data else '검산 기록 미작성 · 아래 질문은 초고용입니다.')
            for line in (manuscript.review_path(data) if args.review else manuscript.reading_path(data)):
                print(line)
            return
        if args.check:
            if asset=='editorial.html':
                for note in manuscript.reading_notes(data):
                    print('편집 검토 ·', note)
            return
        if args.output.suffix.lower() != '.html' or args.manuscript.resolve()==args.output.resolve():
            parser.error('원고와 다른 .html 이름을 고르세요')
        template=(Path(__file__).resolve().parents[1]/'assets'/asset).read_text(encoding='utf8')
        slot='<!--LESSON_DATA-->'
        if template.count(slot)!=1:
            raise ValueError('손상된 템플릿 '+asset)
        data.pop('review',None)
        payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
        page=template.replace(slot,'<script type="application/json" id="lesson-data">'+payload+'</script>')
        args.output.write_text(page,encoding='utf8')
        print(args.output)
    except (TypeError,ValueError,ArithmeticError,KeyError,IndexError,SyntaxError,AttributeError,OSError) as exc:
        parser.error(f'{args.manuscript} · {exc}')


if __name__=='__main__':
    main()
