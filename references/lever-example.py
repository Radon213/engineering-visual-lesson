#!/usr/bin/env python3
"""Example with continuous travel and an exact internal balance point."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from connect import Sweep, passage, term
from scene import rationale

LEFT_FORCE, RIGHT_FORCE = 10, 5  # N
LEFT_ARM = 0.6                    # m
NEAR, FAR = 0.6, 1.8
BALANCE = LEFT_FORCE * LEFT_ARM / RIGHT_FORCE


def lever(view, arm):
    # The bar is held horizontal until release. Its angle is not a function of torque.
    pivot, scale = 104, 100
    left, right = pivot - LEFT_ARM * scale, pivot + arm * scale
    view.area([(pivot, 79), (pivot - 19, 108), (pivot + 19, 108)], 'pale')
    view.path([(pivot - 19, 108), (pivot, 79), (pivot + 19, 108)], 'ink')
    view.line(79, 109, 129, 109, 'ink', 3)
    view.box(16, 74, 288, 9, 'ink')
    view.dot(pivot, 79, 'pale', 3)
    view.label(pivot, 53, '회전축')
    view.line(pivot, 64, pivot, 73, 'ink')
    for x, load, size, color, fill in [(left, 10, 43, 'blue', 'sea'),
                                       (right, 5, 30, 'rust', 'sand')]:
        # Label the force on the bar, not the mass of the block.
        view.label(x, 14, f'{load} N', color)
        view.box(x-size/2, 74-size, size, size, fill)
        view.line(x-size/2, 74-size, x+size/2, 74-size, color, 2.5)
        view.arrow(x, 68-4.4*load, x, 68, color, 2.4, 8)
    for x, color in [(left, 'blue'), (pivot, 'muted'), (right, 'rust')]:
        view.line(x, 85, x, 124, color, 1, True)
    view.bracket(left, 124, pivot, 124, 'blue')
    view.bracket(pivot, 124, right, 124, 'rust')
    view.label((pivot+left)/2, 142, '0.6 m', 'blue')
    view.label((pivot+right)/2, 142, '0.6 m', 'rust', name='distance')
    # Both torque bars have the same zero and scale, independent of the force drawing.
    start, unit = 122, 19
    view.line(start, 155, start, 204, 'muted')
    for key, y, moment, color in [('left', 165, LEFT_FORCE * LEFT_ARM, 'blue'),
                                  ('right', 194, RIGHT_FORCE * arm, 'rust')]:
        view.caption(key, 9, y, 'start')
        view.box(start, y-6, unit*moment, 12, color, key)
    x = start + unit * LEFT_FORCE * LEFT_ARM
    view.line(x, 153, x, 205, 'ink', 1.3, True)


def lesson():
    entry = '수평으로 잡아 둔 막대의 양쪽에 추를 놓습니다. 왼쪽 추는 오른쪽 추보다 두 배 무겁습니다.'
    why = '같은 힘이라도 회전축에서 두 배 멀리 누르면 막대를 돌리는 효과도 두 배가 됩니다.'
    limit = '힘을 비스듬히 주면 막대를 따라 잰 길이를 그대로 곱할 수 없습니다.'
    balance = '오른쪽 힘이 절반이므로 오른쪽 거리가 두 배일 때 두 모멘트가 같습니다.'
    tied = '두 막대의 끝이 나란합니다. 양쪽이 돌리려는 방향이 반대여서 서로 상쇄됩니다.'
    left = '왼쪽 모멘트가 더 큽니다. 손을 놓으면 왼쪽이 내려가기 시작합니다.'
    right = '오른쪽 모멘트가 더 큽니다. 더 가벼운 추 쪽이 내려가기 시작합니다.'
    views = passage(
        '오른쪽 추를 어디에 놓으면 균형을 이룰까요?',
        '두 막대로 [left]와 [right]를 비교합니다. '
        '오른쪽은 음의 방향이라 그만큼 뺍니다.',
        [term('M', '합모멘트', '회전축을 기준으로 어느 쪽이 내려가기 시작할지 봅니다.',
              r'M=F_L\ell-F_R r', '양수면 왼쪽, 음수면 오른쪽이 내려가기 시작합니다.'), '=',
         term(r'F_L\ell', '왼쪽 모멘트', '회전축 왼쪽에서 아래로 누릅니다.',
              r'F_L\ell=10\,\mathrm{N}\times0.6\,\mathrm{m}', '이 크기는 6 N·m로 고정되어 있습니다.', 'left', 'blue'), '-',
         term(r'F_R r', '오른쪽 모멘트', '오른쪽 추를 옮겨도 누르는 힘은 같습니다.',
              r'F_R r=5\,\mathrm{N}\times r', '거리만 두 배가 되면 이 크기도 두 배가 됩니다.', 'right', 'orange')],
        height=214, draw=lever, start=1, control='회전축에서 오른쪽 추까지의 거리',
        fixed='수평 막대의 왼쪽은 10 N으로 0.6 m에서 누릅니다. 오른쪽은 5 N이고 누르는 지점만 옮깁니다.',
        cases=[(NEAR, '같은 거리', left, '두 힘의 거리는 같고 왼쪽 모멘트 막대가 두 배 깁니다.'),
               (BALANCE, '균형', tied, '왼쪽 0.6 m, 오른쪽 1.2 m에서 두 막대가 같은 길이입니다.'),
               (FAR, '세 배 거리', right, '오른쪽 모멘트 막대가 왼쪽의 한 배 반입니다.')],
        sweep=Sweep(ends=['가까이', '멀리'], ticks=600, display=(NEAR, FAR, 3, ' m'),
                    grab=[164, 284, 19, 80], read='distance',
                    between=[(left, '오른쪽 막대가 왼쪽 끝의 기준선에 미치지 않습니다.'),
                             (right, '오른쪽 막대가 왼쪽 끝의 기준선을 넘어갑니다.')]))
    return dict(
        version=2, course='정역학 · 한 축에 대한 모멘트', title='가벼운 추가 무거운 추를 들어 올릴 수 있을까?',
        intro='시소에서 무게가 그대로인 채 자리를 옮기면 내려가는 쪽이 달라집니다. 손을 놓기 직전에 무엇을 비교해야 할까요?',
        goal='같은 회전축에 대해 각 힘이 돌리는 방향과 크기를 따져 균형을 판단합니다.',
        source='힘의 모멘트 정의로 구성한 교육용 모형입니다. 힘과 거리는 가정한 값입니다. 운동 궤적을 계산한 그림은 아닙니다.',
        conditions='수평 막대가 정지한 순간을 봅니다. 본문에서는 막대 자체의 무게를 무시합니다. 회전축에는 마찰이 없고 각 힘은 한 점에 수직으로 작용합니다.',
        symbols={}, constants=dict(FL=LEFT_FORCE, FR=RIGHT_FORCE, L=LEFT_ARM),
        verify=[dict(expr='FL*L-FR*0.6', expected=3), dict(expr='FL*L-FR*1.2', expected=0),
                dict(expr='FL*L-FR*1.8', expected=-3), dict(expr='FL*L-FR*1.5+3*0.5', expected=0)],
        sections=[dict(id='pivot', title='힘과 거리를 함께 봅니다', blocks=[
            dict(type='p', text=entry+' 막대 자체의 무게와 축의 마찰은 무시합니다.'),
            dict(type='p', text='회전축을 중심으로 물체를 돌리려는 힘의 효과를 **모멘트**라고 합니다. '
                 '막대에 수직으로 누를 때 모멘트의 크기는 힘과 회전축까지 거리의 곱입니다. '+why),
            dict(type='p', text=r'왼쪽 힘 $F_L$은 10 N이고 축에서 왼쪽 추까지의 거리 $\ell$은 0.6 m입니다. '
                 r'오른쪽 힘 $F_R$은 5 N입니다. 오른쪽 거리 $r$만 바꿉니다.'),
            dict(type='p', text='두 힘이 막대를 서로 반대 방향으로 돌립니다. 왼쪽이 내려가는 쪽을 양수로 정해 두 효과를 더한 값이 **합모멘트** $M$입니다.'),
            *views,
            dict(type='p', text=balance+' 오른쪽 추를 그보다 더 멀리 놓으면 오른쪽이 내려가고 무거운 왼쪽 추가 올라갑니다.'),
            dict(type='p', text=limit+' 이때는 회전축에서 힘이 작용하는 직선에 수선을 내린 뒤 그 길이를 씁니다.')])],
        checks=[dict(prompt='오른쪽 추를 축에서 1.5 m 떨어진 곳에 둡니다. 이번에는 막대의 무게도 고려합니다. 막대가 축의 왼쪽 0.5 m 지점에서 3 N으로 누르는 효과를 내면 손을 놓을 때 어느 쪽이 내려갈까요?',
                     options=['왼쪽입니다.', '균형을 유지합니다.', '오른쪽입니다.'], correct=1, revisit='pivot',
                     feedback=['왼쪽 힘에 3 N을 먼저 더하면 두 힘의 거리가 달랐던 점을 놓칩니다. 막대가 더하는 효과는 1.5 N·m입니다.',
                               r'왼쪽 모멘트는 $10\times0.6+3\times0.5=7.5$ N·m입니다. 오른쪽도 $5\times1.5=7.5$ N·m여서 서로 상쇄됩니다.',
                               '두 추만 계산하면 오른쪽이 1.5 N·m 더 큽니다. 막대의 무게가 그만큼 왼쪽을 더 돌리려 합니다.'])],
        recall='힘이 작용하는 직선이 축을 통과한다면 그 힘의 모멘트가 얼마인지, 어떤 거리를 썼는지 설명해 보세요.',
        review=dict(premise='수평인 막대를 아래로 눌러 같은 축에 대한 모멘트의 부호를 정한다.',
                    limit='정지 상태에서 회전하기 시작하는 방향만 판단한다. 각도나 시간은 이 식으로 정해지지 않는다.',
                    prose=[dict(section='pivot', entry=entry, why=why, limit=limit,
                                misread='무거운 쪽이 언제나 내려간다.', ask='누르는 힘은 그대로 두고 균형이 깨지게 하려면 무엇을 바꿀까?')],
                    figures=[dict(setup='왼쪽 10 N과 0.6 m, 오른쪽 5 N을 고정한다.',
                                  edge='오른쪽 거리 0.6, 1.2, 1.8 m에서 합모멘트는 각각 +3, 0, −3 N·m다.',
                                  design=rationale('무거운 추 쪽이 언제나 내려간다.', '오른쪽 추의 무게는 그대로인데 막대 끝의 순서가 뒤집힌다.',
                                                   '각도를 그리면 정지 직후의 토크로 최종 자세까지 정해진다고 오해한다.',
                                                   '두 힘과 왼쪽 거리, 아래 두 막대의 공통 눈금을 유지한다.',
                                                   '두 곱을 따로 계산하며 같은 축을 기준으로 방향을 기억해야 한다.'))],
                    checks=[dict(change='막대 자체 무게가 만드는 모멘트를 포함한다.', retained='두 힘과 왼쪽 거리, 수평이며 정지한 순간을 유지한다.',
                                 feasible='왼쪽에 질량이 더 모인 막대의 무게중심을 축 왼쪽 0.5 m에 둘 수 있다.',
                                 options=['왼쪽 전체 힘에 0.6 m를 곱하면 7.8로 과대평가된다.',
                                          '무게중심에 대한 합은 10×0.1+18×0.5−5×2=0이다. 축 반력은 18 N이다.',
                                          '막대 무게를 빼면 합은 −1.5 N·m이다.'])]))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="새로 만들 원고의 .json 경로")
    out = parser.parse_args().output
    if out.suffix.lower() != '.json':
        parser.error("출력 경로는 .json이어야 합니다.")
    text = json.dumps(lesson(), ensure_ascii=False, indent=2) + '\n'
    try:
        with out.open('x', encoding='utf8') as dst:
            dst.write(text)
    except FileExistsError:
        parser.error("원고를 보존했습니다. 새 경로를 고르세요. " + str(out))
