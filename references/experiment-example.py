#!/usr/bin/env python3
"""Run with an output JSON path, then use scripts/render.py. No extra packages."""
import argparse
import json
import sys
from math import cos, pi, sqrt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from scene import Drawing, fmt, mode, rationale, samples, scene


def build():
    # Use one horizontal coordinate and one vertical unit for both plots.
    x = lambda t: 171 + 272*t            # time in cycles
    y = lambda row, v: (78, 228)[row] - 29*v
    paper = Drawing()
    paper.line(12, 14, 46, 14, 'blue', 3)
    paper.label(54, 14, '기준 파형', 'blue', 'start')
    paper.line(173, 14, 207, 14, 'rust', 3, True)
    paper.label(215, 14, '앞선 파형', 'rust', 'start')
    paper.label(12, 143, '같은 시각의 합', 'violet', 'start')
    for row, limit in enumerate((1, 2)):
        for v in (-limit, 0, limit):
            paper.line(x(-.5), y(row, v), x(.5), y(row, v), 'rule' if not v else 'hint')
            paper.label(28, y(row, v), str(v), 'muted', 'end', 14)
        paper.line(x(0), y(row, -limit), x(0), y(row, limit), 'hint', 1, True)
    for t, label in [(-.5, '−½'), (0, '0'), (.5, '½')]:
        paper.label(x(t), 305, label, 'muted')
    paper.label(x(.25), 305, '시간 / 주기', 'muted', size=14)
    frames = []
    for i in range(49):
        # Include both individual peaks AND the peak of the sum in the samples.
        shift = i/96
        wave = lambda t: cos(2*pi*t)
        ts = samples(-.5, .5, 192)
        a, b = [wave(t) for t in ts], [wave(t+shift) for t in ts]
        total = [p+q for p, q in zip(a, b)]
        peak_time, peak = -shift/2, 2*cos(pi*shift)
        assert abs(max(total)-peak) < 1e-12 and abs(max(b)-1) < 1e-12
        if i == 24:
            assert abs(peak-sqrt(2)) < 1e-12
        g = Drawing()
        for row, data, color, dashed in [(0, a, 'blue', False), (0, b, 'rust', True), (1, total, 'violet', False)]:
            g.path([(x(t), y(row, v)) for t, v in zip(ts, data)], color, 2.5, dashed)
        g.label(308, 143, '최댓값 '+fmt(peak, 3), 'violet', 'end')
        for row, v in [(0, peak/2), (1, peak)]:
            g.line(x(peak_time), y(row, -1 if not row else -2),
                   x(peak_time), y(row, 1 if not row else 2), 'violet', 1.6, True)
            g.dot(x(peak_time), y(row, v), 'violet', 5, name='sample'+str(row))
        if i == 0:
            note = '꼭대기가 겹쳐 두 높이가 동시에 1에 닿습니다. 합은 2까지 올라갑니다.'
        elif i == 48:
            note = '어느 때나 한쪽이 올라간 만큼 다른 쪽이 내려갑니다. 표시한 순간을 포함해 합은 줄곧 0입니다.'
        else:
            note = '두 꼭대기 사이에서 높이가 각각 '+fmt(peak/2, 3)+' 정도일 때 합이 가장 큽니다. 이때도 어느 쪽도 1에 닿지 않습니다.'
        frames.append(g.state(fmt(i*180/48, 3)+'°', note,
                              '왼쪽으로 '+fmt(shift, 3)+'주기 이동. 합의 최댓값은 '+fmt(peak, 3)+'.'))
    figure = scene('높이가 각각 1까지 올라가면 합은 꼭 2까지 닿을까요?',
                   '보라색 점 둘은 같은 시각을 짚습니다. 위에서는 두 파형의 높이가 같고 아래에서는 그 두 높이를 더합니다.',
                   319, '위상 차', [mode('두 파형의 합', frames, [('일치', 0), ('¼주기', 24), ('½주기', 48)])],
                   24, base=paper)
    reason = '각 파형의 꼭대기는 서로 다른 시각에 옵니다.'
    claim = '합이 2에 닿으려면 두 파형이 동시에 꼭대기에 있어야 합니다.'
    answers = ['계속 0입니다.', '1까지 올라갑니다.', '2까지 올라갑니다.']
    feedback = [r'합을 구하면 $a+(-a)=0$입니다. 이번에는 두 번째 높이를 뺍니다.',
                r'한 파형만 보았습니다. 첫째 높이가 $1$인 순간 둘째 높이는 $-1$입니다.',
                r'두 번째 높이의 부호를 뒤집으면 차이는 $a-(-a)=2a$입니다. $a=1$에서 $2$가 됩니다.']
    return dict(
        version=2, course='신호와 시스템', title='꼭대기를 따로 더해도 될까?',
        intro='두 파형의 진폭과 주기는 같습니다. 하나만 왼쪽으로 ¼주기 옮깁니다.',
        goal='어느 때의 높이를 더해야 합의 최댓값이 되는지 짚어 봅니다.',
        symbols={'a':['a','에이','기준 파형의 현재 높이'], 'b':['b','비','앞선 파형의 현재 높이']},
        conditions='같은 주기, 진폭 1인 코사인 두 개를 한 주기 동안 비교합니다. 높이는 무차원입니다.',
        source='수업용으로 구성한 두 코사인과 합의 최댓값을 덧셈정리로 검산했습니다.',
        hero=figure,
        sections=[dict(id='together', title='한 시각에서 두 높이 읽기', blocks=[
            dict(type='p', text=reason+' ¼주기 차이라면 한쪽이 꼭대기에 있을 때 다른 쪽의 높이는 0입니다.'),
            dict(type='p', text=r'두 꼭대기의 한가운데 시각에는 기준 높이 $@a$와 앞선 높이 $@b$가 모두 $\sqrt{2}/2$입니다.'),
            dict(type='p', text=r'두 높이를 같은 순간에 더해야 합니다. 앞선 파형의 꼭대기에서는 합이 1인데 가운데 시각에는 두 높이의 합 $@a+@b$가 더 큽니다. 두 높이를 더한 최댓값은 $\sqrt{2}$입니다.'),
            dict(type='p', text=claim+' 반 주기 어긋나면 두 높이가 부호만 달라 합은 항상 0입니다.'),
            dict(type='detail', title='가운데가 왜 가장 높을까요?', blocks=[
                dict(type='p', text=r'한 바퀴에서 지난 각도를 $\theta$, 두 파형의 위상 차를 $\phi$라 합시다. 두 파형은 $@a=\cos\theta$, $@b=\cos(\theta+\phi)$입니다.'),
                dict(type='p', text=r'합은 $2\cos(\phi/2)\cos(\theta+\phi/2)$입니다. 반 주기까지는 앞의 계수가 음수가 되지 않습니다.'),
                dict(type='p', text=r'따라서 뒤의 코사인이 1이 되는 $\theta=-\phi/2$에서 가장 높습니다. 반 주기 차이면 앞의 계수가 0이라 모든 시각이 동점입니다.')])])],
        checks=[dict(prompt=r'반 주기 어긋난 두 파형에서 합을 차이 $@a-@b$로 바꾸면 어떻게 될까요?',
                     options=answers, correct=2, feedback=feedback, revisit='together')],
        recall='두 파형을 가리고 ¼주기, 반 주기 차이에서 각각 합의 꼭대기가 어디로 가는지 설명해 보세요.',
        verify=[dict(expr='2*cos(pi/4)', expected=sqrt(2))],
        review=dict(
            premise='진폭과 주기가 같은 두 코사인.', limit='진폭이 다르면 가운데가 최댓점이라는 논증이 깨진다.',
            prose=[dict(section='together', entry='한쪽이 꼭대기에 있을 때 다른 쪽의 높이는 0입니다.',
                        why='두 높이를 같은 순간에 더해야 합니다.', limit='반 주기 어긋나면 두 높이가 부호만 달라 합은 항상 0입니다.',
                        misread='서로 다른 시각에 읽은 최댓값을 더해도 된다고 생각한다.',
                        ask='합이 2에 도달하는 순간 두 파형은 각각 얼마일까?')],
            bridge=dict(claim=claim, support=reason, test='반 주기에서 빼기로 바꾸면 차이의 최댓값은 2다.'),
            figures=[dict(setup='¼주기에서 합은 √2이고 두 파형의 꼭대기는 떨어져 있다.',
                          edge='반 주기에서는 모든 시각이 동점이므로 한 점만 최적이라고 읽지 않는다.',
                          design=rationale('진폭이 각각 1이면 합도 늘 2까지 오른다고 생각할 수 있다.',
                              '두 봉우리와 그 사이에 있는 합의 봉우리를 같은 시각의 점으로 맞춘다.',
                              '합의 진폭 막대만으로는 높이를 서로 다른 때에서 가져온 실수가 보이지 않는다.',
                              '진폭과 주기, 축척을 고정하고 둘째 파형의 출발 위상만 바꾼다.',
                              '그림을 덮으면 두 파형의 꼭대기 시각과 두 높이가 같아지는 시각을 암산해야 한다.'))],
            checks=[dict(change='합 대신 차이를 구한다.', retained='두 진폭과 주기는 그대로다.',
                         feasible='반 주기이므로 둘째 높이는 언제나 첫째의 반대다.', options=feedback)]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="새로 만들 원고의 .json 경로")
    out = parser.parse_args().output
    if out.suffix.lower() != '.json':
        parser.error("출력 경로는 .json이어야 합니다.")
    text = json.dumps(build(), ensure_ascii=False, separators=(',', ':')) + '\n'
    try:
        with out.open('x', encoding='utf8') as dst:
            dst.write(text)
    except FileExistsError:
        parser.error("원고를 보존했습니다. 새 경로를 고르세요. " + str(out))
