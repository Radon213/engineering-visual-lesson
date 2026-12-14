"""Bind precomputed Manim vectors to exactly the occurrences that produced them.

Pure Python, including when a score is present. Neither the reader nor the
ordinary renderer invokes TeX, evaluates animation code or imports Manim.
"""
from hashlib import sha256
import json
from pathlib import Path
import re

from manuscript import load, require

VERSION = 1
FPS = 60


def transforms(document):
    """Include players nested in optional explanations, in manuscript order."""
    def visit(item):
        if isinstance(item, list):
            for sub in item:
                yield from visit(sub)
        elif isinstance(item, dict):
            if item.get('type') == 'transform':
                yield item
            else:
                for sub in item.values():
                    yield from visit(sub)
    for section in document['sections']:
        for i, block in enumerate(visit(section['blocks']), 1):
            yield section['id'] + '/' + str(i), block


def read_plan(source):
    path=Path(source).with_suffix('.choreography.json')
    if not path.exists() and not path.is_symlink():
        return dict(atoms={},steps={})
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=4*1024*1024,
            '로컬 Manim 연출 파일을 확인하세요.')
    plan=load(path)
    require(isinstance(plan,dict) and set(plan)=={'atoms','steps'} and
            all(isinstance(x,dict) for x in plan.values()), '연출 파일에 atoms와 steps가 필요합니다.')
    return plan


def signature(document, plan):
    # Only the substitution of referenced symbols can change the typesetting.
    blocks = list(transforms(document))
    keys = re.findall(r'@([a-zA-Z][a-zA-Z0-9]*)', json.dumps(blocks))
    names = {i:document['symbols'][i][0] for i in keys if i in document['symbols']}
    text = json.dumps([blocks, names, plan], sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return sha256(text.encode()).hexdigest()


def sidecar(source):
    return Path(source).with_suffix('.motion.json')


def validate(document, score, plan):
    """Strict numeric tracks and local outlines only. Never accept SVG markup."""
    require(isinstance(score, dict) and set(score) ==
            {'version','fps','manim','signature','shapes','groups'}, 'Manim 벡터 파일 형식 오류')
    require(type(score['version']) is int and score['version'] == VERSION and
            type(score['fps']) is int and score['fps'] == FPS and isinstance(score['manim'], str) and
            re.fullmatch(r'\d+(\.\d+){2}', score['manim']), '지원하지 않는 Manim 벡터 버전')
    require(score['signature'] == signature(document, plan),
            '전개 원고 또는 연출과 Manim 벡터가 다릅니다. --manim으로 다시 만들거나 --plain으로 비교본을 확인하세요.')
    shapes = score['shapes']
    require(isinstance(shapes, list) and 0 < len(shapes) <= 20000 and
            all(isinstance(s, str) and 0 < len(s) <= 500000 and
                re.fullmatch(r'M[MCLZ0-9, .\-]+Z', s) for s in shapes), 'Manim 윤곽선 오류')
    blocks = list(transforms(document))
    require(isinstance(score['groups'], list) and len(score['groups']) == len(blocks),
            'Manim 전개 묶음 수 불일치')
    for (label, block), group in zip(blocks, score['groups']):
        require(isinstance(group,list) and len(group) == len(block['moves']), label+' Manim 단계 수 불일치')
        for i, step in enumerate(group, 1):
            where = f'{label} · {i}단계 Manim'
            require(isinstance(step,dict) and set(step)=={'view','beats'}, where+' 필드 오류')
            box = step['view']
            require(isinstance(box,list) and len(box)==4 and
                    all(type(x) is int and abs(x) <= 100000 for x in box)
                    and min(box[2:])>0, where+' 화면 범위 오류')
            require(isinstance(step['beats'],list) and 1 <= len(step['beats']) <= 12, where+' 동작 수 오류')
            for beat in step['beats']:
                require(isinstance(beat,dict) and set(beat)=={'n','caption','tracks'} and
                        type(beat['n']) is int and 24 <= beat['n'] <= FPS*15 and
                        isinstance(beat['caption'],str) and len(beat['caption'])<=250 and
                        isinstance(beat['tracks'],list) and 1 <= len(beat['tracks']) <= 800,
                        where+' 동작 형식 오류')
                seen = set()
                for track in beat['tracks']:
                    require(isinstance(track,list) and len(track)==4, where+' 항의 동작 형식 오류')
                    key, shape, first, values=track
                    require(isinstance(key,str) and re.fullmatch(r'[a-zA-Z0-9_.!-]{1,80}', key)
                            and key not in seen, where+' 항 이름 오류')
                    seen.add(key)
                    require(type(shape) is int and 0<=shape<len(shapes) and type(first) is int
                            and isinstance(values, list) and first >= 0 and len(values)>=6
                            and len(values)%6==0 and first+len(values)//6<=beat['n']+1 and
                            all(type(v) is int and abs(v)<=100000 for v in values) and
                            all(0<=min(axis)<=max(axis)<=1000 for axis in
                                (values[2::6],values[3::6],values[4::6])) and
                            max(map(abs,values[5::6]))<=1000, where+' 항의 좌표·시간·색 오류')
    return blocks


def bind(document, path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and
            path.stat().st_size <= 64*1024*1024, '로컬 Manim 벡터 파일을 확인하세요.')
    score = load(path)
    source=path.with_name(path.name.removesuffix('.motion.json')+'.json')
    blocks = validate(document, score, read_plan(source))
    # Use numeric references so identical outlines are embedded only once.
    for i, (_, block) in enumerate(blocks):
        block['_motion'] = i
    document['_motion'] = {k:score[k] for k in ('shapes','groups','fps','manim')}
    return sum(len(g) for g in score['groups'])

