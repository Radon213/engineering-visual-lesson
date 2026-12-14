// Executed in the offline page, without machine paths or a browser extension.
// Probe cubic fills, not just bounding boxes. This checks stored poses, not
// student comprehension, the algebra, or physical display frame rates.
function auditMotion(score) {
  if(!score)score=JSON.parse(document.getElementById('lesson-data').textContent)._motion;
  if(!score)return null;
  const c=document.createElement('canvas').getContext('2d');
  const shapes=score.shapes.map(d=>new Path2D(d));
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.style.cssText='position:absolute;visibility:hidden;inset:0;pointer-events:none';
  document.body.append(svg);
  const rects=score.shapes.map(d=>{
    const p=document.createElementNS(svg.namespaceURI,'path');
    p.setAttribute('d',d);
    svg.append(p);
    return p.getBBox();
  });
  svg.remove();
  function objects(shot,f){
    return shot.tracks.map(([name,shape,from,data])=>{
      const i=Math.min(data.length-6,Math.max(0,6*(f-from)));
      const x=data[i],y=data[i+1],w=data[i+2]/1000,h=data[i+3]/1000;
      const box=rects[shape],base=name.replace(/!$/,'');
      return {name,base,shape,x,y,w,h,alpha:data[i+4],l:x+box.x*w,r:x+(box.x+box.width)*w,
        t:y+box.y*h,b:y+(box.y+box.height)*h};
    });
  }
  function inside(o,x,y){
    return c.isPointInPath(shapes[o.shape],(x-o.x)/o.w,(y-o.y)/o.h);
  }
  function intersect(a,b){
    const xmax=Math.min(a.r,b.r),ymax=Math.min(a.b,b.b);
    for(let y=Math.max(a.t,b.t)+3;y<ymax;y+=12)
      for(let x=Math.max(a.l,b.l)+3;x<xmax;x+=12)
        if(inside(a,x,y)&&inside(b,x,y))return true;
    return false;
  }
  function signature(list){
    return list.filter(o=>o.alpha>0).map(o=>[o.shape,o.x,o.y,o.w,o.h,o.alpha].join(',')).sort().join(' ');
  }
  const shared=(a,b)=>a.shape===b.shape && a.x===b.x && a.y===b.y && (!a.alpha||!b.alpha);
  const totals={steps:0,beats:0,poses:0,overlap:{},clip:{},jumps:{},empty:{},missing:{},worstDelta:0};
  function fail(type,key,frame){
    const item=totals[type][key]??=[frame,frame,0];
    item[1]=frame;item[2]++;
  }
  for(const [i,group] of score.groups.entries()){
    for(const [j,step] of group.entries()){
      let prev;
      totals.steps++;
      const [x,y,w,h]=step.view;
      for(const [k,beat] of step.beats.entries()){
        totals.beats++;
        const id=[i+1,j+1,k+1].join('/');
        const start=objects(beat,0),end=objects(beat,beat.n);
        if(prev&&signature(prev)!==signature(start))fail('jumps',id,0);
        // '=' (or the supporting equation) alone used to clear the empty
        // check. Track contributors to each side at BOTH endpoints. A term
        // crossing the equals sign is still visible while it is in flight.
        const eq=start.findIndex(o=>o.name==='eq');
        const sides=[-1,1].map(sign=>start.flatMap((o,n)=>
          n!==eq&&o.name!=='premise'&&eq>=0&&[start,end].some(row=>
            row[n].alpha>0&&sign*(row[n].x-row[eq].x)>0)?[n]:[]));
        for(let f=0;f<=beat.n;f++){
          const list=objects(beat,f);
          totals.poses++;
          if(!list.some(a=>a.alpha>=400))fail('empty',id,f);
          if(eq>=0){
            if(list[eq].alpha<600)fail('missing',id+' eq',f);
            sides.forEach((indices,s)=>{
              if(!indices.some(n=>list[n].alpha>=600))
                fail('missing',id+(s?' right':' left'),f);
            });
          }
          for(let n=0;n<list.length;n++){
            const a=list[n];
            if(f&&Math.abs(a.alpha-prev[n].alpha)>500)fail('jumps',id+' '+a.name+' alpha',f);
            if(a.alpha<40)continue;
            if(a.l<x||a.r>x+w||a.t<y||a.b>y+h)fail('clip',id+' '+a.name,f);
            if(f&&prev[n].alpha>=40){
              const travel=Math.hypot(prev[n].x-a.x,prev[n].y-a.y);
              totals.worstDelta=Math.max(totals.worstDelta,Math.round(travel));
              // A visible step larger than a whole em in 1/60s, or a
              // scale change above half size, deserves a slower path.
              if(travel>498||Math.abs(a.w-prev[n].w)>.5||Math.abs(a.h-prev[n].h)>.5)
                fail('jumps',id+' '+a.name+' motion',f);
            }
            for(let r=n+1;r<list.length;r++){
              const b=list[r];
              if(b.alpha<40||a.base===b.base||a.l>b.r||b.l>a.r||a.t>b.b||b.t>a.b)continue;
              // A split/merge has a shared silhouette at its actual endpoint.
              // This does not permit equal letters to cross halfway through.
              if(f<beat.n*.38&&shared(start[n],start[r])||f>beat.n*.62&&shared(end[n],end[r]))continue;
              if(intersect(a,b))fail('overlap',id+' '+a.name+'×'+b.name,f);
            }
          }
          prev=list;
        }
      }
    }
  }
  return totals;
}

module.exports=auditMotion;


// One pass through the real slider and mounted SVG. The return path must be
// byte-identical even after visiting the end of another beat.
module.exports.verifyPlayer=async function verifyPlayer(player,options={}){
  const pick=player.querySelector('.ev-choose'),slider=player.querySelector('input[type=range]');
  const start=pick.value,time=slider.value,errors=[];
  const transport=player.querySelector('.ev-transport');
  let center;
  let minEm=Infinity;
  function set(node,val,type){
    node.value=val;
    node.dispatchEvent(new Event(type,{bubbles:true}));
  }
  for(let i=0;i<pick.length;i++){
    set(pick,i,'change');
    await Promise.resolve();
    const stage=player.querySelector('.ev-stage'),svg=stage.querySelector('.ev-math-art');
    const warn=m=>errors.push([player.getAttribute('aria-label'),i+1,m]);
    if(!svg){warn('벡터 누락');break}
    // MathTex's 10 pt at default scale takes about 498 viewBox units per em.
    // The actual ink height varies with the glyph and its position in scripts.
    const em=498*svg.getScreenCTM().a;
    minEm=Math.min(minEm,em);
    if(!(em>=(options.minEm||16)))warn('수식이 작습니다. 긴 식을 나누세요. 약 '+em.toFixed(1)+'px/em');
    function pose(t){
      set(slider,t,'input');
      const shots=svg.querySelectorAll('g[visibility="visible"]');
      if(shots.length!==1){warn('동작 선택 오류');return ''}
      const shown=[...shots[0].children].filter(p=>+p.getAttribute('opacity')>.04);
      if(!shown.length||shown.some(n=>!n.getAttribute('d')||!n.getAttribute('transform')||
        n.getAttribute('transform').includes('NaN')))warn('빈 식 또는 좌표 오류');
      return shown.map(p=>[p.dataset.id,p.getAttribute('transform'),p.getAttribute('opacity'),p.style.fill]).join('|');
    }
    const a=pose(0),m=pose(337),b=pose(1000);
    if(!a||a===b)warn('변화 없음');
    if(m!==pose(337))warn('같은 시점으로 되감기 실패');
    if(svg.clientWidth<1||svg.clientHeight<1||player.scrollWidth>player.clientWidth+1||
      stage.scrollWidth>stage.clientWidth+1||stage.querySelector('.katex-error'))
      warn('벡터 또는 해설이 화면 밖에 있습니다.');
    const play=player.querySelector('.ev-play');
    if(!['재생','이어서 재생'].includes(play.getAttribute('aria-label'))||play.dataset.playing==='true')warn('자동재생');
    if(transport){
      await Promise.resolve();
      const box=play.getBoundingClientRect(),y=box.top+box.height/2+scrollY;
      if(center===undefined)center=y;
      if(Math.abs(center-y)>1)warn('단계가 바뀌면서 재생 버튼이 움직입니다.');
      const controls=transport.querySelectorAll('button,input,select');
      for(const control of controls){
        const rect=control.getBoundingClientRect();
        if(!control.getAttribute('aria-label')||Math.min(rect.width,rect.height)<44)
          warn('조작 이름 또는 터치 영역 확인 '+control.className);
      }
      if(slider.clientWidth<Math.min(168,player.clientWidth*.55))warn('재생 막대가 너무 짧습니다.');
      if(transport.querySelectorAll('.ev-divisions i').length!==svg.querySelectorAll('[data-shot]').length-1)
        warn('중간 동작의 눈금 수를 확인하세요.');
      transport.querySelector('.ev-nudge-forward').click();await Promise.resolve();
      if(+slider.value<=337||play.dataset.playing!=='false')warn('한 프레임 전진 실패');
      transport.querySelector('.ev-nudge-back').click();await Promise.resolve();
      if(+slider.value!==337||pose(337)!==m)warn('한 프레임 복귀 실패');
      set(slider,925,'input');await Promise.resolve();
      const value=transport.querySelector('.ev-value'),bounds=value.getBoundingClientRect();
      if(value.textContent!=='92.5%'||slider.getAttribute('aria-valuetext')!==value.textContent||
         bounds.height>18||bounds.top<stage.getBoundingClientRect().bottom-1)
        warn('진행률이 여러 줄로 꺾이거나 식을 가립니다.');
      set(slider,1000,'input');await Promise.resolve();
      if(play.getAttribute('aria-label')!==(i+1<pick.length?'다음 단계 재생':'처음부터 재생'))
        warn('끝까지 본 뒤의 재생 동작 확인');
      if(play.scrollWidth>play.clientWidth+1)warn('재생 동작 이름이 잘립니다.');
    }
  }
  set(pick,start,'change');await Promise.resolve();set(slider,time,'input');
  return options.metrics?{errors,minEm}:errors;
};

