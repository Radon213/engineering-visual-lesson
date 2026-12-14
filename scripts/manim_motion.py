#!/usr/bin/env python3
"""Compile reviewed v2 transform blocks to a portable local Manim score.

Run with the author's Manim interpreter, latex and dvisvgm, never in the
browser. Example: python scripts/manim_motion.py lesson.json
"""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode=True
import manuscript
import motion_data as tracks


def viewport(beats):
    from manim_tex import BOXES
    # Inspect every pose, not just the two endpoint formulas.
    w = 1200
    up = down = 550
    for beat in beats:
        for _,shape,_,data in beat['tracks']:
            a,b = BOXES[shape]
            for i in range(0,len(data),6):
                x,y,s,h,op,_ = data[i:i+6]
                if not op:
                    continue
                half_h=b*h/1000
                w=max(w,abs(x)+a*s/1000)
                up=max(up,-y+half_h)
                down=max(down,y+half_h)
    w,up,down=[math.ceil(x+125) for x in (w,up,down)]
    return [-w,-up,2*w,up+down]


def compile_book(doc, plan):
    from manim_tex import SHAPES, Formula, m, safe
    from manim_plan import direct
    from manim_auto import automatic

    require = manuscript.require
    require(set(plan)=={'atoms','steps'} and all(isinstance(x,dict) for x in plan.values()),
            '연출 파일에는 atoms와 steps가 필요합니다.')
    special = dict(plan['steps'])
    atoms = {key:safe(value) for key,value in plan['atoms'].items()}
    groups=[]
    for label,block in tracks.transforms(doc):
        steps=[]
        lines=[block['start']]+[move['next'] for move in block['moves']]
        rendered={}
        def formula(n):
            if n not in rendered:
                rendered[n]=Formula(lines[n],doc['symbols'])
            return copy.deepcopy(rendered[n])
        for i,move in enumerate(block['moves']):
            name=label+'/'+str(i+1)
            origin=move.get('base',i)
            try:
                if name in special:
                    beats=direct(special.pop(name),atoms,lines[origin],move,doc['symbols'])
                else:
                    other=Formula(move['given'],doc['symbols']) if 'given' in move else None
                    beats=automatic(formula(origin),formula(i+1),other,move)
                steps.append(dict(view=viewport(beats),beats=beats))
            except Exception as e:
                raise ValueError(f'{name} {move["title"]} · {e}') from e
        print(label,len(steps),'단계',sum(len(s['beats']) for s in steps),'동작',flush=True)
        groups.append(steps)
    require(groups, 'transform 전개가 없습니다.')
    require(not special, '해당 단계가 없는 연출 '+', '.join(special))
    score = dict(version=tracks.VERSION, fps=tracks.FPS, manim=m.__version__,
                 signature=tracks.signature(doc,plan),shapes=SHAPES,groups=groups)
    tracks.validate(doc,score,plan)
    return score


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manuscript',type=Path)
    args=parser.parse_args()
    source=args.manuscript.resolve()
    plan_path=source.with_suffix('.choreography.json')
    dest=tracks.sidecar(source)
    try:
        manuscript.require(source.suffix=='.json' and source!=plan_path and source!=dest,
                           '원고 .json 경로 확인')
        doc=manuscript.validate(manuscript.load(source),source.parent)
        plan=tracks.read_plan(source)
        from shutil import which
        for tool in ('latex','dvisvgm'):
            manuscript.require(which(tool),f'{tool}을 찾지 못했습니다. 제작 환경을 확인하세요.')
        cwd=Path.cwd()
        with tempfile.TemporaryDirectory(prefix='lesson-manim-') as temp:
            try:
                os.chdir(temp)
                import manim as m
                m.config.verbosity='ERROR'
                with m.tempconfig(dict(media_dir=temp,renderer='cairo',disable_caching=True)):
                    score=compile_book(doc,plan)
            finally:
                os.chdir(cwd)
        data=json.dumps(score,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
        manuscript.require(len(data)<=64*1024*1024,'전개를 여러 수업으로 나누세요.')
        with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
            tmp=Path(temp)/dest.name
            tmp.write_bytes(data)
            tmp.replace(dest)
        print(f"Manim {score['manim']} · {len(score['shapes'])} 윤곽 · {len(data)} B · {dest}")
    except ImportError as exc:
        parser.error(f'Manim 제작 환경이 필요합니다. references/manim.md 확인 · {exc}')
    except (TypeError,ValueError,ArithmeticError,KeyError,IndexError,AttributeError,OSError,RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()

