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

def audit(data):
    """Read-only release gate. Never manufacture an author's missing evidence."""
    from manuscript import (first_pass, notation_checks, review_figures, require,
                            visual_review)
    from connections import passages
    from prose import paragraphs, reading

    require('review' in data,'--audit · 새 완성본에는 review가 필요합니다. 초고는 --check로 확인하세요.')
    review=data['review']
    for i,row in enumerate(review['checks'],1):
        for field in ('retained','feasible'):
            require(field in row,f'--audit · review.checks {i} · {field} 누락 · 유지 조건과 실제 가능한 예를 따로 확인하세요.')
    print('연습 검산 기록',len(review['checks']),'문제 · 보기 수와 유지 조건, 가능한 예 확인')

    def terms(blocks,where):
        for n,block in enumerate(blocks,1):
            key=f'{where} #{n}'
            if block['type']=='equation':
                for k,part in enumerate(block['parts'],1):
                    require(part.get('op') or part.get('explain'),
                            f'{key} · equation.parts {k} · {part["tex"]}의 explain에 이유·식·해석이 필요합니다.')
            elif block['type']=='transform':
                for k,move in enumerate(block['moves'],1):
                    require(move.get('meanings'),f'{key} · transform.moves {k} · 움직이는 항의 meanings가 필요합니다.')
            terms(block.get('blocks',block.get('more',[])),key)
    for section in data['sections']:
        terms(section['blocks'],section['id'])
    issues=[*first_pass(data),*notation_checks(data)]
    if issues:
        print(*issues,sep='\n')
        raise ValueError('--audit · 문장과 수식 표기 오류 · --focus로 해당 위치를 확인하세요.')
    print('표기·본문 수식 분량 통과 · 문장과 그림의 실제 일치는 직접 판정하세요.')

    if any(len(paragraphs(s))>=2 for s in data['sections']):
        # Exhaust each existing check, including the coverage test at the end.
        for _ in reading(data):
            pass
        print('본문 인용 대조',len(review['prose']),'장면 · --prose에서 이유와 적용 범위를 읽으세요.')
    else:
        print('본문 인용 대조 비대상 · 한 장면에 펼침 밖 문단이 2개 미만입니다. --proof에서 근거를 직접 확인하세요.')

    figures=list(review_figures(data))
    if figures or review.get('omitted'):
        for _ in visual_review(data):
            pass
        print('시각 선택 기록 · 그림',len(figures),'개 · 생략',len(review.get('omitted',[])),'개 · --visual에서 조건을 대조하세요.')
    else:
        print('시각 선택 기록 비대상 · 검사할 그림과 생략 후보가 없습니다.')
    count=sum(1 for _ in passages(data))
    print(f'문장·그림·식 연결 {count}곳 · --links에서 대조하세요.' if count
          else '문장·그림·식 연결 비대상 · 연결 문단이 없습니다.')
    print('완성 원고 기록 검사 통과 · 수학적 타당성, 출처와 실제 화면은 별도로 확인하세요.')


def main():
    import sys
    sys.dont_write_bytecode = True
    import manuscript
    import motion_data
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manuscript',type=Path)
    parser.add_argument('output',type=Path,nargs='?')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--audit',action='store_true',help='Check v2 evidence, writing, figures and transfer coverage without building')
    modes.add_argument('--check',action='store_true',help='Validate only, never write')
    modes.add_argument('--focus',action='store_true',help='Check inline math, index notation and precision labels in a new v2 lesson')
    modes.add_argument('--proof',action='store_true',help='Show the v2 reading path with optional explanations closed')
    modes.add_argument('--review',action='store_true',help='Compare figure conditions and answer checks with the manuscript')
    modes.add_argument('--visual',action='store_true',help='Require author decisions and contrast representative visual states')
    modes.add_argument('--links',action='store_true',help='Cross-check prose, named marks, equation terms and the final step')
    modes.add_argument('--prose',action='store_true',help='Read the v2 paragraphs without formulas and locate the author’s quoted reasons')
    animation=parser.add_mutually_exclusive_group()
    animation.add_argument('--manim', action='store_true', help='Compile reviewed local transform blocks with Manim before building HTML')
    animation.add_argument('--plain', action='store_true', help='Use only the KaTeX comparison viewer and ignore the motion file')
    parser.add_argument('--diagnostic', action='store_true', help='Build an offline adaptive prerequisite diagnostic HTML from a diagnostic.json spec')
    args = parser.parse_args()
    if (args.audit or args.check or args.proof or args.review or args.focus or args.visual or args.prose or args.links) == bool(args.output):
        parser.error('출력 HTML 파일, --audit, --check, --focus, --proof, --review, --visual, --prose, --links 중 하나를 지정하세요')
    if args.output and (args.output.suffix.lower() != '.html' or args.output.is_symlink()
                        or args.manuscript.resolve()==args.output.resolve()
                        or (args.output.exists() and args.manuscript.exists() and args.output.samefile(args.manuscript))):
        parser.error('원고와 다른 일반 .html 파일을 고르세요')
    if args.manim and not args.output:
        parser.error('--manim은 검토를 마친 원고를 HTML로 빌드할 때 사용하세요.')
    try:
        data=manuscript.load(args.manuscript)
        if 'diagnostic' in data or args.diagnostic:
            import diagnostic
            if args.manim or args.audit or args.proof or args.review or args.focus or args.visual or args.prose or args.links:
                parser.error('진단 원고는 --check 또는 출력 HTML 빌드(--diagnostic)만 지원합니다.')
            data=diagnostic.validate(data)
            asset='diagnostic.html'
            print('진단 · 개념',len(data['nodes']),'· 최대 문항',data['maxQuestions'])
        elif 'version' in data:
            data=manuscript.validate(data,args.manuscript.resolve().parent)
            asset='editorial.html'
            print('v2 · 장면',len(data['sections']),'· 확인 문제',len(data['checks']))
            vectors=motion_data.sidecar(args.manuscript)
            if args.manim:
                import os
                import subprocess
                author=Path.home()/'.local/share/engineering-visual-lesson/manim-0.22.1/bin/python'
                python=os.getenv('EVL_MANIM_PYTHON') or (author if author.is_file() else sys.executable)
                tool=Path(__file__).resolve().with_name('manim_motion.py')
                if subprocess.run([python,'-B',tool,args.manuscript]).returncode:
                    parser.error('Manim 제작 실패 · 이전 벡터를 재사용하지 않았습니다. references/manim.md를 확인하세요.')
            if not args.plain and (vectors.exists() or args.manim):
                steps=motion_data.bind(data,vectors)
                print('Manim',data['_motion']['manim'],'·',steps,'단계 · 원고와 벡터 대조 완료')
            elif args.output and any(motion_data.transforms(data)):
                print('KaTeX 전후 비교 · 한 화면에서 이동을 보려면 검토 후 --manim으로 빌드하세요.')
        else:
            if args.manim:
                parser.error('--manim은 v2 transform 원고용입니다.')
            data.setdefault('related',[])
            data.setdefault('theme','advanced')
            validate(data)
            asset='reader.html'
            print('v1 · 기존 원고')
        if args.audit:
            if asset!='editorial.html':
                parser.error('--audit은 완성 원고 v2 전용입니다. v1은 --check로 검사하세요.')
            audit(data)
            return
        if args.links:
            if asset!='editorial.html':
                parser.error('--links는 원고 v2 전용입니다.')
            from connections import proof
            for line in proof(data):
                print(line)
            return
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
        if args.prose:
            if asset!='editorial.html':
                parser.error('--prose는 원고 v2 전용입니다.')
            import prose
            for line in prose.reading(data):
                print(line)
            return
        if args.visual:
            if asset!='editorial.html':
                parser.error('--visual은 원고 v2 전용입니다.')
            for line in manuscript.visual_review(data):
                print(line)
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
        if asset=='editorial.html' and (data.get('collection') or
                any(b['type']=='experiment' for b in manuscript.review_figures(data))):
            asset='experiments.html'
            from scene import pack_trace
            if data.get('collection') and not any(manuscript.review_figures(data)):
                asset='reading.html'
            from connections import passages
            if any(passages(data)):
                asset='connected.html'
            for b in manuscript.review_figures(data):
                if b['type']=='experiment':
                    pack_trace(b)
        template=(Path(__file__).resolve().parents[1]/'assets'/asset).read_text(encoding='utf8')
        slot='<!--LESSON_DATA-->'
        if template.count(slot)!=1:
            raise ValueError('손상된 템플릿 '+asset)
        if 'version' in data:
            for key in ('review','constants','verify'):
                data.pop(key,None)
        payload=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<','\\u003c')
        page=template.replace(slot,'<script type="application/json" id="lesson-data">'+payload+'</script>')
        args.output.write_text(page,encoding='utf8')
        print(args.output)
    except (TypeError,ValueError,ArithmeticError,KeyError,IndexError,SyntaxError,AttributeError,OSError) as exc:
        parser.error(f'{args.manuscript} · {exc}')


if __name__=='__main__':
    main()
