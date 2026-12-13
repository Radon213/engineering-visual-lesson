#!/usr/bin/env python3
"""Offline smoke and negative tests for an unpacked skill. No dependency installs."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REF=ROOT/'references'
RENDER=ROOT/'scripts'/'render.py'


def run(folder, source, target, good=True, reason=None):
    r=subprocess.run([sys.executable,'-B',str(RENDER),str(source),str(target)], cwd=folder,
                     capture_output=True, encoding='utf8')
    if good != (r.returncode==0):
        raise RuntimeError(source.name+' unexpected result '+r.stdout+r.stderr)
    if not good and (target.exists() or 'Traceback' in r.stderr):
        raise RuntimeError(source.name+' 오류 원고를 출력했거나 예외 처리가 누락됨')
    if reason and reason not in r.stderr+r.stdout:
        raise RuntimeError(source.name+' 예상과 다른 진단 '+r.stdout+r.stderr)


def main():
    with tempfile.TemporaryDirectory(prefix='engineering lesson ') as tmp:
        work=Path(tmp)
        for name in ['charging','wall','difference','pages','flow','grade','rc-example']:
            result=work/(name+'.html')
            run(work,REF/(name+'.json'),result)
            if '<!--LESSON_DATA-->' in result.read_text(encoding='utf8') or 'id="lesson-data"' not in result.read_text(encoding='utf8'):
                raise RuntimeError('원고 삽입 실패 '+name)
            previous=result.read_bytes()
            run(work,REF/(name+'.json'),result)
            if previous!=result.read_bytes():
                raise RuntimeError('비결정적 결과 '+name)
            if name!='rc-example':
                subprocess.check_output([sys.executable,'-B',str(RENDER),str(REF/(name+'.json')),'--focus'],
                                        cwd=work,encoding='utf8')
                proof=subprocess.check_output([sys.executable,'-B',str(RENDER),str(REF/(name+'.json')),'--proof'],
                                              cwd=work,encoding='utf8')
                if '## 연습 질문' not in proof or 'data:image/' in proof or (
                        name=='charging' and '교정 전용 · 수치 전환' not in proof):
                    raise RuntimeError('기본 경로 교정 오류 '+name)
        small=(REF/'manuscript.md').read_text(encoding='utf8').split('```json')[1].split('```')[0]
        src=work/'새 수업 원고.json'
        src.write_text(small,encoding='utf8')
        run(work,src,work/'논리.html')
        def focus(data,code):
            src.write_text(json.dumps(data),encoding='utf8')
            check=subprocess.run([sys.executable,'-B',str(RENDER),str(src),'--focus'],
                                 cwd=work,encoding='utf8',stdout=subprocess.PIPE)
            if check.returncode!=code:
                raise RuntimeError('초독 문단 검사 오류 '+check.stdout)
            return check.stdout
        draft=json.loads(small)
        prose={'type':'p','text':'재료가 달라지면 측정값도 반드시 바뀝니다. '+'$T$ '*5}
        grid={'type':'table','title':'센서 두 개','columns':['시각','왼쪽','오른쪽'],
              'rows':[['오전','$0$','정확히 $0$'],['오후','약 $-3$','약 $−3$']],'caption':'측정값의 차이를 봅니다.'}
        draft['sections'][0]['blocks'].extend([prose,grid])
        output=focus(draft,1)
        if not all(s in output for s in ['식 5곳','모든 행','측정값도 반드시']):
            raise RuntimeError('문단·표·조건 교정 누락')
        prose['text']='$T$ '*4+'변화량을 봅니다.'
        grid['rows'][1][2]='$3$'
        if '모든 행' in focus(draft,0):
            raise RuntimeError('부호가 다른 수치가 합쳐졌습니다.')
        sheet=json.loads(json.dumps(draft))
        body=sheet['sections'][0]['blocks']
        measurements={'type':'table','title':'세 센서의 출력','columns':['시각','가','나','다'],
                      'rows':[['오전','−2','$3$','1'],['정오','0','1','5'],['오후','1','2','약 3 V']],
                      'caption':'시간에 따라 어느 방향으로 변할까요?'}
        body.append(measurements)
        if '본문에서 비교할 수치 9칸' not in focus(sheet,1):
            raise RuntimeError('숫자가 반복되는 표를 놓쳤습니다.')
        body[-1]={'type':'detail','title':'세 센서의 값은?','blocks':[measurements]}
        focus(sheet,0)
        body[-1]=dict(measurements,rows=[[k,'0','1','0'] for k in '가나다'])
        focus(sheet,0)  # A truth table can be the smallest useful diagram.
        draft['intro']='전압 $V$와 전류 $I$로 전력 $P$를 구합니다.'
        if '도입 · 식 3곳' not in focus(draft,1):
            raise RuntimeError('도입 식 수 누락')
        draft['intro']='전압 $V$와 전류 $I$가 함께 올라가면 어떻게 될까요?'
        focus(draft,0)
        prose['text']='x^(2)(t_a)와 온도 T_{i}를 비교합니다.'
        if '그대로 노출' not in focus(draft,1):
            raise RuntimeError('평문에 남은 지수 표기 누락')
        prose['text']='프로그램 코드의 x^(2)와 수식 $T_{i}$를 구분합니다.'
        focus(draft,0)
        prose['text']='sensor_id, A_B_C, input_x, x_i, x^2'
        focus(draft,0)
        prose['text']='측정 간격이 바뀌면 결과를 보장할 수 없습니다. 반드시 더 측정해야 합니다.'
        grid['rows'][1]=['반올림 전 참값','$0.333$','0']
        found=focus(draft,1)
        if not all(k in found for k in ('표시값을 구분','보장 범위와 다음 단정','반드시 더 측정')):
            raise RuntimeError('표 안의 정밀도와 뒤 문장 단정 대조 누락')
        for label,value in [('유한소수인 참값','0.125'),('정확한 값',r'$1/3 \approx 0.333$'),
                            ('참값','0.333…'),('반올림 전 값','약 −0.167')]:
            grid['rows'][1]=[label,value,'0']
            focus(draft,0)
        prose['text']='측정값은 0.667 V입니다. 참값과 비교해 봅니다.'
        focus(draft,0)
        demo=json.loads(json.dumps(draft))
        demo['hero']={'type':'plot','title':'전류를 올릴 때의 변화',
                      'xLabel':'전류 크기 (A)','yLabel':'출력 (V)','x':[-1,0,1,2,3],
                      'series':[{'name':'가','values':[1,0,-1,0,3]},
                                {'name':'나','values':[1,0,1],'end':2}],
                      'start':3,'caption':'두 전류를 비교합니다.'}
        text=focus(demo,1)
        if not all(s in text for s in ('음수 표본','같은 양수','3 → 3','나 ·')):
            raise RuntimeError('첫 그림의 부호·끝점 대조 누락')
        demo['hero']['xLabel']='전류 크기의 변화 (A)'
        focus(demo,0)
        demo['hero']['xLabel']='전류 (A)'
        demo['hero']['series'][0]['values']=[1,0,-1e-16,0,3]
        if '같은 양수' in focus(demo,0):
            raise RuntimeError('반올림 잔차를 부호 변화로 오인했습니다.')
        comparison=json.loads((REF/'grade.json').read_text(encoding='utf8'))
        operation=next(b for s in comparison['sections'] for b in s['blocks'] if b['type']=='derive')
        # The equations are necessary. Their explanations can repeat them
        # individually or pile up across rows, even with short paragraphs.
        grading=comparison.pop('review')
        saved=dict(operation['steps'][0])
        operation['steps'][0]['whyNum']='반올림 전 값 0.333을 두 배 합니다.'
        if '표시값을 구분' not in focus(comparison,1):
            raise RuntimeError('수치 전환 정밀도 확인 누락')
        operation['steps'][0]['whyNum']='첫 항 k^(1)(s)만 바꿉니다.'
        if 'whyNum' not in focus(comparison,1):
            raise RuntimeError('수치 전환 기호 확인 누락')
        operation['steps'][0]=saved
        repeated=json.loads(json.dumps(comparison))
        pair=next(b for sec in repeated['sections'] for b in sec['blocks'] if b['type']=='derive')['steps'][:2]
        for k,step in enumerate(pair):
            step.pop('whyNum',None)
            for a,num in zip(step['rhs'],(['1+2'],['1','+2'])[k]):
                a['num']=num
        if '숫자 전환 1–2줄' not in focus(repeated,1):
            raise RuntimeError('수치 전환에서 사라진 연산 누락')
        pair[1]['whyNum']='같은 값을 다른 기호로 읽으므로 수치는 달라지지 않습니다.'
        focus(repeated,0)
        steps=operation['steps']
        saved=[s['why'] for s in steps]
        steps[0]['why']='위 식의 길이는 '+'$d$ '*4+'입니다.'
        if '전개 해설 1줄 · 식 4곳' not in focus(comparison,1):
            raise RuntimeError('전개 한 줄 해설의 반복 누락')
        for step,n in zip(steps,[3,2,3]):
            step['why']='길이와 높이를 '+'$d$ '*n+'로 표시합니다.'
        if '전개 해설 1–3줄 · 식 8곳' not in focus(comparison,1):
            raise RuntimeError('전개 해설의 연속 반복 누락')
        steps[2]['why']='두 기준이 같은 거리를 가리킵니다.'
        focus(comparison,0)
        for step,reason in zip(steps,saved):
            step['why']=reason
        comparison['review']=grading
        pair=operation['steps'][1]
        pair['rhs'][0]['num']='−0.13'
        pair['rhs'][1]['num']='+0.67'
        pair['whyNum']='반올림하기 전의 합은 0.535입니다.'
        proof=focus(comparison,0)
        if not all(x in proof for x in ('비교 그림 1','학생 설명','저자 기록','-0.13+0.67 = 0.54','0.535')):
            raise RuntimeError('패널 조건 대조나 표시값 재계산 누락')
        pair['rhs'][1]['num']='+0.67/2'
        if '화면에 보이는 수만' in focus(comparison,0):
            raise RuntimeError('단순 합이 아닌 식을 잘못 계산했습니다.')
        # Editorial metadata stays with the editable source. Same content
        # with or without the audit yields byte-identical student material.
        ramp=json.loads((REF/'grade.json').read_text(encoding='utf8'))
        notes=ramp.pop('review')
        src.write_text(json.dumps(ramp),encoding='utf8')
        run(work,src,work/'no-review.html')
        if (work/'no-review.html').read_bytes()!=(work/'grade.html').read_bytes():
            raise RuntimeError('교정용 필드가 수업 자료를 바꿨습니다.')
        def audit(path):
            return subprocess.check_output([sys.executable,'-B',str(RENDER),str(path),'--review'],
                                           cwd=work,encoding='utf8')
        results=audit(REF/'grade.json')
        lookup=json.loads(json.dumps(dict(ramp,review=notes)))
        lookup['sections'][-1]['blocks'].append(measurements)
        lookup['review']['lookups']={measurements['title']:'정오에 나 센서의 전압을 찾아 교정 기기에 입력한다.'}
        focus(lookup,0)
        extra=json.loads(json.dumps(draft))
        extra['symbols']['z']=['z','제트','전하량의 편차','C','음수이면 크기가 줄어든다']
        extra['sections'][0]['blocks'].extend([
            {'type':'p','text':'전하량과 감도를 구분합니다.','term':'감도','aside':'전하량이 변할 때 출력이 변하는 비율입니다.'},
            {'type':'equation','title':'전하량의 제곱','parts':[{'tex':'@z^2','note':'전하량과 같은 값'}]}])
        short=focus(extra,0)
        if not all(s in short for s in ('기호 @z','감도 ↔ 전하량','@z^2 ↔ 전하량')):
            raise RuntimeError('기호·용어·항별 설명의 대조가 누락되었습니다.')
        terms=[{'tex':'a','note':'기본 요금'},{'tex':'+','op':True},
               {'tex':'b @z^2','note':'편차로 인한 비용'},{'tex':'+','op':True},
               {'tex':'c','note':'유지비'}]
        reason={'type':'p','text':'앞의 두 항은 편차에 무관합니다.'}
        extra['sections'][0]['blocks'].extend([
            {'type':'equation','title':'세 비용','parts':terms},reason])
        mismatch=focus(extra,1)
        if not all(s in mismatch for s in ('위치로만 짚은 항','a〔기본 요금〕 + b @z^2〔편차로 인한 비용〕 + c〔유지비〕','첫 장면')):
            raise RuntimeError('도입 또는 식의 실제 순서와 지시어 대조가 누락되었습니다.')
        reason['text']='기본 요금과 유지비는 편차가 바뀌어도 그대로입니다.'
        focus(extra,0)
        reason['text']='앞의 두 항 중 편차에 따라 바뀌는 것은 $b @z^2$뿐입니다.'
        if '항의 순서 대조' not in focus(extra,0):
            raise RuntimeError('기호로 짚은 항도 순서와 뜻을 대조합니다.')
        terms[0]['tex']='a+d'
        reason['text']='앞의 세 항 중 편차에 따라 바뀌는 것은 $b @z^2$뿐입니다.'
        focus(extra,0)
        if not all(pair['because'] in results for pair in notes['questions']):
            raise RuntimeError('개별 질문의 근거가 교정본에 없습니다.')
        if ('검산 기록 미작성' not in audit(src) or notes['limit'] not in results
                or any(value not in results for value in notes['bridge'].values())
                or notes['checks'][0]['feasible'] not in results
                or notes['figures'][0]['edge'] not in results
                or any(option not in results for option in notes['checks'][0]['options'])):
            raise RuntimeError('그림·연습 검산 기록 누락')
        # Older reviews, before the two quotes were added, remain valid.
        original=dict(notes)
        original.pop('questions')
        bridge=original.pop('bridge')
        original['checks']=[{k:v for k,v in test.items() if k!='feasible'} for test in notes['checks']]
        src.write_text(json.dumps(dict(ramp,review=original)),encoding='utf8')
        if original['limit'] not in audit(src):
            raise RuntimeError('기존 검산 기록 누락')
        # Quotes use either manuscript IDs or the expanded proofreading form.
        for sym in ('@L','L'):
            trial=dict(notes,bridge=dict(bridge,support='수평으로 $'+sym+'$만큼 가서'))
            src.write_text(json.dumps(dict(ramp,review=trial)),encoding='utf8')
            if '수평으로 $L$만큼 가서' not in audit(src):
                raise RuntimeError('기본 경로 대조에서 기호 치환 누락')
        # Moving an indispensable reason to supplementary material must break
        # the proof, even if the exact words still exist in the file.
        move=json.loads(json.dumps(dict(ramp,review=notes)))
        move['sections'][-1]['blocks'][1]['steps'][0]['why']='길이가 바뀝니다.'
        move['sections'][-1]['blocks'].append({'type':'detail','title':'어디가 바뀌었나요?',
            'blocks':[{'type':'p','text':bridge['support']}]})
        src.write_text(json.dumps(move),encoding='utf8')
        run(work,src,work/'off-path.html',False,'review.bridge.support')
        # Review the exact words and quantities students will read. Deliberately
        # use a different presentation and examples than in the worked sample.
        claim=json.loads(json.dumps(ramp))
        claim['hero']={'type':'table','title':'두 번 측정한 저항',
                       'columns':['시점','저항'], 'rows':[['처음','1.5 Ω'],['나중','2 Ω']],
                       'caption':'같은 온도에서 비교합니다.'}
        claim['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'1.5 Ω에서 저항이 바뀌면 전류도 바뀝니다.'},
            {'type':'p','text':'측정 구간 전체에서 모든 값이 일정합니다.'}]
        claim['checks'][0]['feedback'][0]='전압은 항상 같습니다.'
        src.write_text(json.dumps(claim),encoding='utf8')
        printed=audit(src)
        expected=('처음 | 1.5 Ω','나중 | 2 Ω','1.5 Ω에서 저항이 바뀌면',
                  '측정 구간 전체에서','전압은 항상 같습니다.')
        if not all(word in printed for word in expected):
            raise RuntimeError('그림의 실제 값 또는 단정 문장 대조 누락')
        # A weak incidental phrase must not mask the later, stronger claim.
        draft=json.loads(json.dumps(ramp))
        draft['symbols']['T']=['T','티','보충에서만 쓰는 온도','K']
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'양변을 정리하면 부호가 바뀝니다.'},
            {'type':'p','text':'주위 조건이 달라지면 열평형이 더는 성립하지 않습니다.'},
            {'type':'p','text':'기준을 정할 수 없어 계산이 실패합니다.'},
            {'type':'p','text':'두 물체의 온도 차가 사라지면 열평형에 도달합니다.'},
            {'type':'detail','title':'단위는 무엇인가요?',
             'blocks':[{'type':'p','text':'절대 온도 $@T$의 단위는 K입니다.'}]}]
        q=draft['checks'][0]
        q['prompt']='두 물체의 온도 차가 사라지면 어떻게 됩니까?'
        q['options'][q['correct']]='열평형에 도달합니다.'
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if ('주위 조건이 달라지면 열평형이 더는 성립하지 않습니다.' not in printed
                or '계산이 실패합니다.' not in printed or '기본 설명에 없는 기호 · @T' not in printed
                or '→ 올라간 높이' not in printed
                or '두 물체의 온도 차가 사라지면 열평형에 도달합니다.' not in printed):
            raise RuntimeError('긴 원고에서 단정·기호 첫 사용·이미 푼 상황 검토 누락')
        # A single reading need not determine what happens on either side.
        draft['title']='센서로 이동 방향을 정할 수 없을까?'
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'방향을 달리해도 한 점에서 전체 길이를 알 수 없습니다.'},
            {'type':'p','text':'한 순간 높이가 기준에 닿으면 이동 방향이 바뀝니다.'}]
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if ('한 순간 높이가 기준에 닿으면 이동 방향이 바뀝니다.' not in printed
                or '같은 관측값을 내는 두 경우' not in printed
                or '가능한 답이 여럿인가' not in printed):
            raise RuntimeError('관측과 주변 변화 또는 제목의 단정 검토 누락')
        # An explanatory table may give away the answer even though unrelated
        # introductory words are a closer lexical match for the new question.
        draft['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'두 물체의 온도 차가 사라지면 어떻게 됩니까?'},
            {'type':'table','title':'관찰할 변화','columns':['상태','현상'],
             'caption':'외부와 열을 주고받지 않는 두 물체를 봅니다.',
             'rows':[['평형','두 접촉면의 온도가 같으므로 열의 순이동도 멈춥니다.'],
                     ['과도','열이 이동합니다.']]}]
        q['feedback'][q['correct']]='두 접촉면의 온도가 같으므로 열의 순이동도 멈춥니다.'
        src.write_text(json.dumps(draft),encoding='utf8')
        printed=audit(src)
        if not any('연결된 표현 후보' in s and '순이동도' in s for s in printed.splitlines()):
            raise RuntimeError('정답 해설에 있는 추론을 미리 제공하는 표 누락')
        # A true exact decimal is fine. Flag candidates for human review,
        # including the second table and the alternate numerical explanation.
        precision=json.loads(json.dumps(ramp))
        precision['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'정확히 일치합니다.'},
            {'type':'p','text':'뜀폭은 0.375 m입니다.'},
            {'type':'table','title':'두 간격','columns':['구간','측정 거리'],
             'rows':[['일치하는 한 쌍','0.125 m'],['반올림 전 참값','0.333 m']],
             'caption':'수평 거리입니다.'}]
        precision['sections'][-1]['blocks'][1]['steps'][0]['whyNum']='정확한 거리 비는 0.667입니다.'
        src.write_text(json.dumps(precision),encoding='utf8')
        lines=audit(src).split('표시한 자릿수로 다시 계산')[-1].split('기호를 처음')[0]
        if '참값 0.333 m' not in lines or '0.667' not in lines or '0.375' in lines:
            raise RuntimeError('표의 행과 수치 전환에 표시한 정밀도 검토 누락')
        prose=json.loads(json.dumps(ramp))
        steps=prose['sections'][-1]['blocks'][1]['steps']
        steps[0]['why']='y_{2}는 두 번째 값입니다.'
        steps[1]['why']='scale_factor 변수와 $y_{2}$를 구별합니다.'
        src.write_text(json.dumps(prose),encoding='utf8')
        alerts=[line for line in audit(src).splitlines() if '일반 글자에 남은 수식 후보' in line]
        if len(alerts)!=1 or 'y_{2}' not in alerts[0] or 'scale_factor' in alerts[0]:
            raise RuntimeError('본문 수식과 평문 코드 구별 누락')
        prose['intro']='출발 높이 $y=1$에서 $x=1$과 $x=2$를 비교합니다.'
        prose['hero']['caption']='거리 $x=1$과 $x=2$에서 비교합니다.'
        prose['sections'][0]['blocks'][:0]=[
            {'type':'p','text':'구간 A의 높이는 $1$, $2$, $3$, $4$입니다.'},
            {'type':'detail','title':'다른 조건은?', 'blocks':[
                {'type':'p','text':'접혀 있는 $1$과 $2$는 빼야 합니다.'}]},
            {'type':'p','text':'구간 B의 높이는 $5$, $6$, $7$, $8$입니다.'},
            {'type':'p','text':'입력이 주기적이면 출력도 주기적이 됩니다.'}]
        src.write_text(json.dumps(prose),encoding='utf8')
        audit_text=audit(src)
        if ('첫 그림 앞뒤' not in audit_text or '식 8곳 · 구간 A의 높이는 ▢' not in audit_text
                or '부분의 성질이 최종 결과' not in audit_text):
            raise RuntimeError('인접한 문단의 식 반복 또는 합성 과정의 가정 검토 누락')
        rejected_reviews=[
            dict(notes,lookups=[]),
            dict(notes,lookups={'없는 표':'두 시각의 출력값'}),
            dict(notes,questions=[]),
            dict(notes,questions=[notes['questions'][0]]*2),
            dict(notes,questions=[dict(ask='분모는?',because='빗면 길이가 5 m이고 높이가 3 m라면')]),
            dict(notes,questions=[dict(ask='수평 거리는?',because=ramp['sections'][0]['blocks'][0]['aside'])]),
            dict(notes,questions=[dict(ask='각도는?',because=notes['limit'])]),
            dict(notes,questions=[dict(ask='어느 양?',because=ramp['sections'][0]['title'])]),
            dict(notes,checks=[dict(notes['checks'][0],retained=' ')]),
            dict(notes,checks=[dict(notes['checks'][0],retained=notes['checks'][0]['change'])]),
            dict(notes,checks=[dict(notes['checks'][0],retained=notes['checks'][0]['feasible'])]),
            dict(notes,checks=[dict(notes['checks'][0],feasible=' ')]),
            dict(notes,checks=[dict(notes['checks'][0],feasible=notes['checks'][0]['change'])]),
            dict(notes,bridge={}),dict(notes,bridge=dict(bridge,test=' ')),
            dict(notes,bridge=dict(bridge,support=bridge['claim'])),
            dict(notes,bridge=dict(bridge,support='각도까지 두 배라고 할 수는 없습니다.')),
            dict(notes,bridge=dict(bridge,claim=ramp['conditions'])),
            dict(notes,bridge=dict(bridge,claim=ramp['checks'][0]['feedback'][1])),
            dict(notes,bridge=dict(bridge,claim=notes['limit'])),
            dict(notes,bridge=dict(bridge,claim='삭제된 결론')),
            dict(notes,limit=''),dict(notes,premise=' '),dict(notes,figures=[]),
            dict(notes,figures=[{'setup':'x','edge':'x'}]),dict(notes,checks=[]),
            dict(notes,checks=[{'change':'x','options':['x','y']}]),
            dict(notes,checks=[{'change':'x','options':['x','x','z']}]),
            dict(notes,checks=[{'change':'x','options':['x','y','']}])
        ]
        for invalid in rejected_reviews:
            src.write_text(json.dumps(dict(ramp,review=invalid)),encoding='utf8')
            run(work,src,work/'reject.html',False)
        sample=json.loads((REF/'charging.json').read_text(encoding='utf8'))
        def compiled(name):
            source=(work/(name+'.html')).read_text(encoding='utf8')
            return json.loads(source.split('id="lesson-data">',1)[1].split('</script>',1)[0])
        if compiled('charging')['hero']['series'][0]['note']!=sample['hero']['series'][0]['note']:
            raise RuntimeError('그래프의 계산 근거 누락')
        ramps=compiled('grade')['hero']
        index=ramp['hero']['probe']['values'].index('4/3')
        if (ramps['probe']['values'][index]!=4/3 or
                ramps['probe']['readouts'][index]!='4/3 ≈ 1.33333' or
                ramps['panels'][0]['items'][-1]['frames'][index][1]!=.65+4/3):
            raise RuntimeError('좌표 계산에 표시용 근사값 사용')
        marked=json.loads(json.dumps(sample))
        marked['hero'].update(markers=[0,10,20],markerLabel='비교 시각')
        src.write_text(json.dumps(marked),encoding='utf8')
        run(work,src,work/'관측 시각.html')
        # Editorial warnings are never a grading shortcut. Check that adding
        # a new parameter does not flag a legitimate transfer question.
        reviewed=json.loads(json.dumps(sample))
        nested=reviewed['sections'][0]['blocks'][1]['blocks']
        nested.append({'type':'p','text':r'$@R = 1200$인 경우를 이미 풀었습니다.'})
        q=reviewed['checks'][0]
        for prompt,expected in [('$@R=1200$일 때의 결과는?',True),
                              ('$@R=1200$이고 시간은 5초라면?',False),
                              ('$@R=120$일 때는?',False)]:
            q['prompt']=prompt
            src.write_text(json.dumps(reviewed),encoding='utf8')
            output=subprocess.check_output([sys.executable,'-B',str(RENDER),str(src),'--check'],
                                           cwd=work,encoding='utf8')
            if ('연습 1번의 조건' in output)!=expected:
                raise RuntimeError('보충·연습 조건 대조 오류 '+prompt)
        reviewed=json.loads(json.dumps(sample))
        derivation=reviewed['sections'][1]['blocks'][1]
        derivation['numericLabel']='저항을 1200 Ω으로 바꿔 0.6 V에서 계산'
        first,step=derivation['steps']
        first['rhs'][0]['num']=r'\dfrac{1-0.6}{1200}'
        first['whyNum']='저항을 1200 Ω으로 바꿉니다. 산술에는 분수를 그대로 씁니다.'
        step.update(opNum='≈',whyNum='표시는 소수 셋째 자리로 반올림합니다.')
        step['rhs'][0]['num']='0.333'
        src.write_text(json.dumps(reviewed),encoding='utf8')
        output=subprocess.check_output([sys.executable,'-B',str(RENDER),str(src),'--proof'],
                                       cwd=work,encoding='utf8')
        if '≈ 0.333' not in output or '소수 셋째 자리' not in output:
            raise RuntimeError('기호식과 수치식 관계 분리 오류')
        sample_math=json.loads((REF/'charging.json').read_text(encoding='utf8'))
        sample_math['sections'][0]['blocks'][0]['text']=r'$\dot{V_C}=\frac{1}{@R}\sqrt{@V}$, $\ddot{\tau}$, $\dot V$'
        src.write_text(json.dumps(sample_math),encoding='utf8')
        run(work,src,work/'braces.html')
        eq=next(i for i,b in enumerate(sample['sections'][0]['blocks']) if b['type']=='equation')
        term=['sections',0,'blocks',eq,'parts',0,'explain']
        cases=[
            (term,['이유','x']),
            (term,['이유','$x$','해석']),
            (term,['이유','@Unknown','해석']),
            (['intro'],r'변화율 $\dot V_C$'),
            (['intro'],r'두 번째 미분 $\ddot @V$'),
            (['intro'],r'제곱근 $\sqrt R$'),
            (['intro'],r'분모 $\frac{1}@V$'),
            (['intro'],r'분자 $\dfrac @I{2}$'),
            (['intro'],r'평균 $\bar \tau$'),
            (['sections',0,'blocks',0,'text'],'$@Unknown$'),
            (['sections',0,'blocks',0,'text'],'이것은 **전압 $@V$** 입니다.'),
            (['sections',0,'blocks',0,'text'],'기호 @V 를 확인합니다.'),
            (['sections',0,'blocks',0,'term'],'문장 속에 없는 낱말'),
            (['sections',0,'blocks',0,'more'],[{'type':'p','text':'더 보기'}]),
            (['sections',0,'blocks'],[{'type':'detail','title':'모두 접기','blocks':[{'type':'p','text':'숨김'}]}]),
            (['hero'],dict(type='compare',title='비교',caption='차이',unit='m',items=[dict(name='A',value=1),dict(name='B',value=True)])),
            (['hero'],dict(type='compare',title='비교',caption='차이',unit='m',items=[dict(name='A',value=1),dict(name='B',value=2)],highlight=2)),
            (['hero','xLabel'],'시간 $@t$ (s)'),
            (['hero','series',0,'name'],'$@V$ (V)'),
            (['hero','series',0,'note'],'$@unlisted$'),
            (['hero','series',0,'note'],'$@R'),
            (['sections',1,'blocks',1,'steps',1,'op'],r'\approx'),
            (['sections',1,'blocks',1,'steps',1,'opNum'],r'\approx'),
            (['sections',1,'blocks',1,'steps',1,'opNum'],'= ≈'),
            (['sections',1,'blocks',1,'title'],'전류 **비교**'),
            (['symbols','V',2],'전압 $V$'),
            (['hero','x',1],0),
            (['hero','yDirection'],'invert'),
            (['hero','markers'],[]),
            (['hero','markers'],[0,True]),
            (['hero','markers'],[0,2,2]),
            (['hero','markers'],[1,0]),
            (['hero','markers'],[0,9999]),
            (['hero','markerLabel'],'표본'),
            (['hero'],dict(marked['hero'],mode='dots')),
            (['hero'],dict(marked['hero'],markerLabel='$@V$')),
            (['hero','series',0,'expect',1,1],321),
            (['hero','series',0,'expr'],'__import__("sys").version'),
            (['hero','series',0,'expr'],'x/0'),
            (['hero','series',0,'end'],4),
            (['hero','series',0,'expr'],'exp(9999)'),
            (['sections',1,'id'],'current'),
            (['checks',0,'correct'],True),
            (['checks',0,'feedback'],['오답']),
            (['checks',0,'revisit'],'none'),
            (['verify',0,'expected'],99),
            (['version'],3),
            (['hero'],dict(type='image',file='../outside.png',alt='그림',title='범위',caption='확인'))
        ]
        nested={'type':'p','text':'숨겨진 문단'}
        for _ in range(4):
            nested={'type':'detail','title':'다음 단계','blocks':[nested]}
        cases.append((['sections',0,'blocks'],[{'type':'p','text':'본문'},nested]))
        sample.setdefault('constants',{})['L']=4
        model=json.loads((REF/'grade.json').read_text(encoding='utf8'))['hero']
        changing=json.loads(json.dumps(model))
        changing['probe']['observations']=['같은 기준을 유지합니다.']*len(changing['probe']['values'])
        changing['panels'][0]['items'][-1]['visibleAt']=[0,2]
        src.write_text(json.dumps(dict(sample,hero=changing,constants={'L':4,**sample.get('constants',{})})),encoding='utf8')
        run(work,src,work/'조절값별 설명.html')
        for indexes in ([-1],[True],[0,0],[12],[0,3,2],[]):
            invalid_model=json.loads(json.dumps(changing))
            invalid_model['panels'][0]['items'][-1]['visibleAt']=indexes
            cases.append((['hero'],invalid_model))
        changing['probe']['observations'].pop()
        cases.append((['hero'],changing))
        model.pop('probe')
        def panel(**obj):
            return [dict(name='비교',alt='상태 변화',items=[obj])]
        cases.extend([
            (['sections',1,'blocks',1,'focusStep'],n) for n in (-1,True,999)
        ])
        for obj in [dict(kind='rect',coords=[1,1,-1,2]),dict(kind='line',coords=[0,1,1,9]),
                    dict(kind='circle',coords=[2,1,2]),dict(kind='arc',coords=[2,2,2,0,'pi']),
                    dict(kind='point',coords=['q',1]),dict(kind='path',coords=[1,1]),
                    dict(kind='polygon',coords=[0,1,1,1]),dict(kind='label',coords=[1,1],text='$x$'),
                    dict(kind='line',coords=[0,0,'__import__("os")',2])]:
            cases.append((['hero'],dict(model,panels=panel(**obj))))
        for values,start,x in [([0,1],0,1),([0,1],-1,'q'),([2,1],0,'q'),([0,2,8],0,'q'),
                               (['1/2',.5],0,'q'),(['q',2],0,'q'),(['1/0',1],0,'q')]:
            cases.append((['hero'],dict(model,panels=panel(kind='point',coords=[x,1]),
                                        probe=dict(label='위치',values=values,start=start))))
        for route,bad in cases:
            data=json.loads(json.dumps(sample))
            cur=data
            for k in route[:-1]:
                cur=cur[k]
            cur[route[-1]]=bad
            src.write_text(json.dumps(data),encoding='utf8')
            run(work,src,work/'reject.html',False)
        for invalid in ['{"version":2,"version":2}', '{"version":2,"title":']:
            src.write_text(invalid,encoding='utf8')
            run(work,src,work/'reject.html',False)
        sample['intro']='앞 문장 </script><script> 뒤 문장'
        src.write_text(json.dumps(sample),encoding='utf8')
        run(work,src,work/'안전한 삽입.html')
        if sample['intro'] in (work/'안전한 삽입.html').read_text(encoding='utf8'):
            raise RuntimeError('스크립트 닫기 문자열 처리 실패')
        print('새 과목 예제 6개와 기존 예제 재생성 일치 · 최소 예제 · 잘못된 원고',
              len(cases)+3+len(rejected_reviews),'개 거부 · 검산 기록 분리와 데이터 삽입 검사 통과')


if __name__=='__main__':
    main()
