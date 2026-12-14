#!/usr/bin/env python3
"""Build a portable v2 manuscript from named geometry, without a PDF or the network."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from connect import passage,term,Sweep,follow
from scene import rationale

def heat(board,k):
    # Two layers in series, same thickness and area, kL=1, kR=k.
    # Distances in this drawing are proportional to temperature differences.
    y=32+108*k/(k+1)
    board.box(36,32,126,108,'pale')
    board.box(162,32,126,108,'sand')
    board.prop('therm',16,73,29)
    board.line(36,32,162,y,'ink',2.5)
    board.line(162,y,288,140,'ink',2.5)
    board.line(36,y,288,y,'rule',1,True)
    board.line(162,y+5,162,150,'hint',1,True)
    board.dot(162,y,'ink',4.1,'square',name='seam')
    board.bracket(36,32,36,y,'blue',2.8,'left')
    board.bracket(288,y,288,140,'rust',2.8,'right')
    board.caption('left',80,y+17)
    board.caption('right',236,y-17)
    board.label(36,15,'고온','muted')
    board.label(288,159,'저온','muted')
    board.label(162,161,'경계','ink')
    board.label(193,15,'온도 ↑','muted')

def ratios(board,k):
    # Separate measured ratio and prediction. Same scale and origin.
    board.line(46,32,46,56,'hint')
    board.line(46,97,46,135,'hint')
    board.line(46,133,285,133,'hint')
    board.line(116,33,116,55,'muted',1.2,True)
    board.line(116,98,116,133,'muted',1.2,True)
    board.label(116,150,'1배','muted')
    board.caption('drop',42,17,'start')
    board.caption('material',42,81,'start')
    board.box(46,33,70*(k/(1+k))/(1/(1+k)),21,'sea','drop')
    board.box(46,98,70*k,21,'sand','material')
    board.line(46+70*k,33,46+70*k,54,'blue',2.8)
    board.line(46+70*k,98,46+70*k,119,'rust',2.8)

def paragraph(text):
    return dict(type='p',text=text)

def transform():
    start=[r'\pick{l}{k_L}D_L',r'\pick{r}{k_R}D_R']
    return dict(type='transform',title='두 재료에서 열이 같은 속도로 흐른다는 조건 쓰기',start=start,moves=[
        dict(title='왼쪽 열전도율로 양변 나누기',
             why='열전도율은 양수라서 나눌 수 있습니다. 왼쪽에는 온도 차만 남습니다.',
             next=[r'D_L',r'\pick{b}{\frac{k_R}{k_L}}\pick{dr}{D_R}'],
             paths=[{'from':['l','r'],'to':['b']}],
             meanings=[['k_L','왼쪽 열전도율','왼쪽 층이 열을 전달하는 능력입니다.'],'→',
                       [r'\frac{k_R}{k_L}','전도율 비','오른쪽을 왼쪽으로 나눕니다.']]),
        dict(title='오른쪽 온도 차로 양변 나누기',
             why='양쪽 바깥의 온도가 다르고 열전도율이 유한하므로 오른쪽 층에서도 온도가 떨어집니다.',
             next=[r'\pick{a}{\frac{D_L}{D_R}}',r'\pick{b}{\frac{k_R}{k_L}}'],
             paths=[{'from':['dr'],'to':['a'],'label':'나누는 온도 차'},{'from':['b'],'to':['b'],'label':'전도율 비'}],
             meanings=[['D_R','오른쪽 온도 차','경계 온도에서 저온 쪽 표면 온도를 뺍니다.'],'→',
                       [r'\frac{D_L}{D_R}','온도 차의 비','왼쪽을 오른쪽으로 나눕니다.']])
    ])

def lesson():
    entry='두께가 같은 두 장의 판을 붙여 벽을 만들었습니다. 두 판에서 온도가 각각 얼마나 떨어지는지 알고 싶습니다.'
    reason='열이 경계에 쌓이지 않으려면 한쪽에서 들어오는 만큼 다른 쪽으로 나가야 합니다.'
    claim='열을 잘 보내는 층일수록 같은 열을 보내는 데 필요한 온도 차가 작습니다.'
    limit='두께가 달라지면 같은 온도 차라도 기울기가 달라집니다. 그때는 각 온도 차를 해당 층의 두께로 나눠 기울기의 크기를 먼저 구합니다.'
    shared=dict(control='오른쪽 층의 열전도율',sync='conductivity',start=1)
    scale=dict(ends=('왼쪽과 같게','세 배'),display=(1,3,3,'배'),ticks=500)
    a=passage('두 층에서 온도가 얼마나 떨어질까요?',
      '왼쪽 표면에서 경계까지 떨어진 폭이 [left]입니다. 경계에서 오른쪽 표면까지 떨어진 폭이 [right]입니다. 둘을 더하면 두 표면 사이의 온도 차가 됩니다.',
      [term('D','전체 온도 차','표면 온도를 고정했습니다.','D=T_L-T_R','층이 바뀌어도 이 차는 그대로입니다.'),'=',
       term('D_L','왼쪽 온도 차','세로 괄호가 길수록 온도가 많이 떨어집니다.','D_L=T_L-T_M','왼쪽 표면과 경계 사이의 차입니다.','left','blue'),'+',
       term('D_R','오른쪽 온도 차','경계부터 찬 표면까지 내려갑니다.','D_R=T_M-T_R','같은 경계 온도는 합에서 지워집니다.','right','orange')],
      draw=heat,height=176,fixed='가로는 벽 속 위치, 세로는 온도입니다. 네모는 두 층이 맞닿은 곳의 온도입니다.',
      sweep=Sweep(**scale,grab=follow('seam','y',142,182),
        between=[('오른쪽에서 열이 더 잘 흐르면 경계 온도가 내려갑니다. 왼쪽에서 떨어지는 온도 차가 그만큼 커집니다.',
                  '경계의 네모가 중간보다 낮습니다. 파란 괄호가 주황 괄호보다 깁니다.')]),
      cases=[(1,'왼쪽과 같게','두 층의 온도 차가 같습니다. 경계 온도는 두 표면 온도의 중간입니다.','왼쪽과 오른쪽 세로 괄호가 같은 길이이고 온도 선이 곧다.'),
             (3,'왼쪽의 세 배','왼쪽 괄호가 더 깁니다. 열을 잘 보내는 오른쪽에서는 온도가 조금만 떨어집니다.','왼쪽 괄호가 오른쪽 괄호의 세 배이고 경계에서 선이 완만해진다.')],**shared)
    b=passage('나누는 순서가 왜 반대일까요?',
      '[drop]는 왼쪽을 오른쪽으로 나눕니다. [material]는 오른쪽을 왼쪽으로 나눕니다. 열전도율이 커진 쪽에서 온도 차가 그만큼 작아져 두 막대의 길이는 같습니다.',
      [term(r'\frac{D_L}{D_R}','온도 차의 비','같은 두께에서 두 온도 차를 비교합니다.',r'D_L/D_R=(T_L-T_M)/(T_M-T_R)','왼쪽이 더 가파르면 이 비는 1보다 큽니다.','drop','blue'),'=',
       term(r'\frac{k_R}{k_L}','전도율 비','열을 잘 보내는 쪽이 분자이면 비가 커집니다.',r'k_R/k_L=D_L/D_R','오른쪽이 더 잘 보내면 왼쪽 온도 차가 더 큽니다.','material','orange')],
      draw=ratios,height=166,fixed='두 막대는 같은 눈금을 씁니다. 두께와 두 표면 온도는 그대로입니다.',
      sweep=Sweep(**scale,grab=[116,256,90,131],
        between=[('오른쪽 재료가 열을 더 잘 보냅니다. 두 막대는 한 배 눈금을 넘어서도 끝이 나란합니다.',
                  '열전도율 비와 온도 차의 비를 나타내는 두 막대가 같은 길이로 늘어납니다.')]),
      cases=[(1,'왼쪽과 같게','열전도율이 같으므로 두 비가 모두 1입니다.','두 막대 끝이 한 배의 점선 위에 있다.'),
             (3,'왼쪽의 세 배','오른쪽이 열을 세 배 잘 보내므로 왼쪽 온도 차가 오른쪽의 세 배입니다.','두 막대 모두 한 배 눈금까지 길이의 세 배다.')],film=transform(),**shared)
    q=dict(prompt='이번에는 왼쪽 층의 열전도율이 오른쪽의 두 배입니다. 두께는 여전히 같습니다. 어느 쪽에서 온도가 더 많이 떨어질까요?',
         options=['왼쪽입니다.','오른쪽입니다.','차이가 없습니다.'],correct=1,revisit='wall',
         feedback=['열을 더 잘 보내는 쪽은 작은 온도 차로 같은 열을 보냅니다.','왼쪽이 두 배 잘 보내므로 오른쪽에서 두 배 많이 떨어집니다.','같은 양의 열이 지나갑니다. 그 열을 보낼 때 필요한 온도 차는 재료에 따라 다릅니다.'])
    def picture(setup,edge,*notes):
        return dict(setup=setup,edge=edge,design=rationale(*notes))
    return dict(version=2,course='열전달  ·  평면 벽',title='같은 두께만큼 가면 온도도 똑같이 떨어질까?',
      intro='찬 쪽에 열을 더 잘 보내는 재료를 댔습니다. 두 재료가 만나는 곳의 온도는 어느 쪽에 가까워질까요?',
      goal='각 층에서 온도가 떨어지는 폭을 보고 어느 층이 열을 더 잘 전달하는지 설명합니다.',
      conditions='두 층은 완전히 맞닿아 있습니다. 단면적은 일정하고 열은 한 방향으로만 흐릅니다. 열원과 접촉 열저항이 없고 각 재료의 열전도율은 양의 상수입니다. 정상 상태에서 두 표면 온도는 서로 다릅니다.',
      source='평면 벽의 정상 열전도와 푸리에 법칙으로 만든 수업용 예입니다. 모식도의 좌표와 재료 비는 설명을 위해 정했습니다.',
      symbols={}, constants={'kl':1,'kr':3,'hot':1,'cold':0},
      verify=[dict(expr='(kl*hot+kr*cold)/(kl+kr)',expected=.25),dict(expr='kl*(hot-0.25)-kr*(0.25-cold)',expected=0),dict(expr='kr/kl',expected=3)],
      sections=[dict(id='wall',title='경계 온도는 무엇이 정할까?',blocks=[
       paragraph(entry),paragraph('왼쪽 표면은 뜨겁고 오른쪽 표면은 차갑습니다. 표면 온도는 계속 그대로입니다. 재료가 열을 얼마나 잘 전달하는지 나타내는 값이 열전도율입니다.'),*a,
       paragraph('열은 옆으로 새지 않고 벽 안에서 새로 생기지도 않습니다. 시간이 지나도 온도가 그대로인 상태를 생각합시다.'),
       paragraph(reason),paragraph('한 층에서 단위 시간에 흐르는 열량은 그 층의 열전도율과 온도 차를 곱한 값에 비례합니다. 두 층의 두께와 단면적이 같아서 비례 상수도 같습니다.'),
       paragraph(claim),paragraph('왼쪽 열전도율을 $k_L$, 오른쪽 열전도율을 $k_R$이라 하면 두 곱이 같다는 조건은 $k_L D_L=k_R D_R$입니다. 예를 들어 오른쪽의 열전도율이 왼쪽의 세 배라고 합시다. 두 곱이 같으려면 오른쪽 온도 차는 왼쪽의 3분의 1이어야 합니다.'),*b,paragraph(limit)])],
      checks=[q],recall='열을 더 잘 보내는 쪽이 바뀌면 경계 온도는 어느 쪽으로 움직일까요? 그동안 두 층을 지나는 열량은 서로 어떤 관계인가요?',
      review=dict(premise='단면적과 두께가 같고 경계에서 열을 만들거나 쌓지 않는다.',limit='두께가 다르면 열전도율만으로 비교할 수 없다.',
        questions=[dict(ask='경계에서 두 열량은 왜 같을까?',because=reason),dict(ask='온도 차가 작은 쪽은?',because=claim)],
        bridge=dict(claim=claim,support=reason,test='왼쪽 열전도율 1, 오른쪽 3에 표면 온도 1과 0이면 경계 온도는 1/4이다. 두 열전도율이 같아지면 경계 온도는 1/2이다.'),
        figures=[picture('두 표면 온도를 고정하고 경계 온도를 바꾼다.','재료가 같으면 두 괄호 길이가 같다.',
           '두께가 같으면 온도 차도 같다.','경계를 기준으로 온도 차 두 개를 직접 잰다.','벽에 색만 입히면 두 차를 정확히 재기 어렵다.','두 층의 두께와 표면 온도를 고정한다.','경계점을 없애면 어느 쪽이 가파른지 읽을 기준이 없다.'),
         picture('반대로 나눈 두 양을 같은 눈금에 놓는다.','한 배이면 두 막대가 모두 점선에 닿는다.',
           '양쪽 비의 분자는 왼쪽 층이다.','온도 차의 비와 거꾸로 나눈 물성 비가 일치한다.','온도 선만 남기면 두 비가 같다는 관계는 여전히 계산해야 한다.','폭과 눈금을 같게 두고 같은 재료를 선택한다.','한 배 선이 없으면 같아지는 경계를 바로 읽기 어렵다.')],
        checks=[dict(change='더 잘 보내는 재료의 방향을 바꾼다.',retained='정상 상태와 두께, 단면적을 유지한다.',feasible='두 전도율을 2와 1로 두면 경계 온도는 2/3이다.',options=['비를 거꾸로 읽었다.','오른쪽의 온도 차가 두 배다.','열량과 온도 차를 섞었다.'])],
        prose=[dict(section='wall',misread='두께가 같으면 온도도 똑같이 떨어진다.',entry=entry,why=reason,limit=limit,ask='더 가파른 온도 선은 무엇을 뜻합니까?')]))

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
