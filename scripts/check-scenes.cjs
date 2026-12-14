// Offline check shared by the pack and by the reproducible studio runs.
// The page is opened with reducedMotion:'reduce'. Test controlled inputs via
// DOM events, and interactive targets via actual taps/keys in audit().
const assert=require('node:assert/strict');
async function sweep(root, full){
  const data=JSON.parse(document.querySelector('#lesson-data').textContent);
  function scenes(node){
    if(!node||typeof node!=='object')return [];
    if(node.type==='experiment')return [node];
    return Object.values(node).flatMap(scenes);
  }
  const b=scenes([data.hero,data.sections])[[...document.querySelectorAll('.ex-lab,.cn-passage')].indexOf(root)];
  if(!b)throw Error('실험 원고가 없습니다.');
  const sid=root.dataset.section||root.closest('section')?.id || b.title;
  const find=q=>root.querySelector(q),list=q=>[...root.querySelectorAll(q)];
  const set=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
  const slider=find('.ex-track input,.cn-track input'), svg=find('.ex-diagram');
  const out={id:sid,states:0,instants:0,modes:0,stops:0,minText:999,minTarget:999,problems:{},near:{},heights:[]};
  let m=0,i=0;
  function log(to,text){
    const key=text.slice(0,150),r=to[key]||(to[key]={count:0,first:[m,i]});
    r.count++;r.last=[m,i];
  }
  function check(ok,text){if(!ok)log(out.problems,text)}
  function collision(tag){log(out.near,tag)}
  function within(r,b,p=0){
    return r.left>=b.left-p&&r.right<=b.right+p&&r.top>=b.top-p&&r.bottom<=b.bottom+p;
  }
  const intersects=(a,b,g=0)=>a.right+g>b.left&&a.left<b.right+g&&a.top<b.bottom+g&&a.bottom+g>b.top;
  function cross(r,x,y,X,Y){
    const inside=(x,y)=>x>=r.left&&x<=r.right&&y>=r.top&&y<=r.bottom;
    if(inside(x,y)||inside(X,Y))return true;
    if(x!==X)for(const q of [r.left,r.right]){
      const t=(q-x)/(X-x);if(t>0&&t<1&&inside(q,y+t*(Y-y)))return true;
    }
    if(y!==Y)for(const q of [r.top,r.bottom]){
      const t=(q-y)/(Y-y);if(t>0&&t<1&&inside(x+t*(X-x),q))return true;
    }
    return false;
  }
  function marks(items){
    const obs=Array.from(svg.children).filter(n=>n.tagName!=='defs'&&n.getAttribute('fill')!=='transparent'&&!n.hasAttribute('data-lens'));
    const bounds=svg.getBoundingClientRect(),fit=bounds.width/320;
    check(bounds.height>12&&Math.abs(bounds.height/fit-b.height)<.35,'그림 종횡비');
    check(obs.length===items.length,'표식 개수');
    const labels=[],lines=[],points=[],objects=[];
    const a=(el,n)=>el.getAttribute(n);
    for(let j=0;j<items.length;j++){
      const [kind,tag,x,y,X,Y,E,F,G]=items[j],el=obs[j];if(!el)continue;
      const eq=(...keys)=>keys.every((k,i)=>+a(el,k)===items[j][i+2]);
      const id=tag||kind;
      check((a(el,'data-part')||'')===tag,id+' 이름');
      if(kind==='line'){
        check(el.tagName==='line'&&eq('x1','y1','x2','y2')&&!!a(el,'stroke-dasharray')===G,id+' 선 좌표');
        lines.push([x,y,X,Y,id]);
      }else if(kind==='label'){
        check(el.tagName==='text'&&el.textContent===X&&eq('x','y'),id+' 글자 내용');
        const box=el.getBoundingClientRect(),size=+a(el,'font-size')*fit;
        out.minText=Math.min(out.minText,size);
        check(size>=11.99,'그림 글자 12px 미만');
        check(within(box,bounds,.6),'글자 잘림 '+X);
        // Central painted band of the font, excluding external leading.
        const r={left:(box.left-bounds.left)/fit,right:(box.right-bounds.left)/fit,top:y-F*.5,bottom:y+F*.5};
        for(const prev of labels)check(!intersects(r,prev),'글자 겹침 '+prev.text+' / '+X);
        labels.push({...r,text:X});
      }else if(kind==='point'){
        const dot=el.getBoundingClientRect();
        check(Math.abs((dot.left+dot.width/2-bounds.left)/fit-x)<.15&&Math.abs((dot.top+dot.height/2-bounds.top)/fit-y)<.15,id+' 점 좌표');
        check(within(dot,bounds,.4),id+' 점 잘림');
        points.push({left:x-Y,right:x+Y,top:y-Y,bottom:y+Y,id,x,y,r:Y,shape:E});
       }else if(kind==='prop'){
        check(el.tagName==='g'&&a(el,'data-object')===Y&&el.children.length>0&&
              a(el,'transform')==='translate('+x+' '+y+') scale('+X/72+')',id+' 사물 좌표');
        const obj=el.getBoundingClientRect();
        check(within(obj,bounds,1),Y+' 잘림');
        objects.push({left:(obj.left-bounds.left)/fit+1,right:(obj.right-bounds.left)/fit-1,
          top:(obj.top-bounds.top)/fit+1,bottom:(obj.bottom-bounds.top)/fit-1,id:Y});
      }else if(kind==='box')check(el.tagName==='rect'&&eq('x','y','width','height'),id+' 면적 좌표');
      else if(kind==='path'||kind==='area'){
        check(el.tagName===(kind==='area'?'polygon':'polyline')&&a(el,'points')===x.join(' '),id+' 경로 좌표');
        if(kind==='path')for(let k=2;k<x.length;k+=2)lines.push([x[k-2],x[k-1],x[k],x[k+1],id]);
      }
    }
    for(const label of labels){
      for(const p of objects)if(intersects(label,p,.2))collision('글자와 사물 확인 '+label.text+' / '+p.id);
      for(const p of points)check(!intersects(label,p,.35),'글자와 점 겹침 '+label.text+' / '+p.id);
      for(const [x,y,X,Y,id] of lines){
        if(label.right<Math.min(x,X)||label.left>Math.max(x,X)||label.bottom<Math.min(y,Y)||label.top>Math.max(y,Y))continue;
        if(cross(label,x,y,X,Y))collision('선 통과 확인 '+label.text+' / '+id);
      }
    }
    // Coincident markers may be intentional (same physical point). Inspect
    // these pairs separately from label collisions, even if all tests pass.
    for(let a=0;a<points.length;a++)for(let b=a+1;b<points.length;b++){
      const A=points[a],B=points[b],d=Math.hypot(A.x-B.x,A.y-B.y);
      if(d<A.r+B.r)collision('점 근접 확인 '+A.id+' / '+B.id);
    }
  }
  if(root.matches('.cn-passage')){
    const stops=list('.cn-stops button'),mode=b.modes[0];
    const rect=el=>el.getBoundingClientRect();
    const entry=svg.innerHTML,baseHeight=rect(root).height;
    const pos=e=>Math.round(rect(e).top+scrollY);
    const s=b.sweep,handle=s?slider:stops[0],top=pos(handle);
    const matches=mode.frames;
    const landmark=j=>s?choose(s.at[j]):Promise.resolve(stops[j].click());
    if(s){
      check(slider.type==='range'&&+slider.min===0&&+slider.max===s.at.at(-1)&&+slider.step===1,'조절 범위');
      check(+slider.value===s.at[b.start]&&!!slider.labels?.length,'연속 조절 초기값·이름');
      check(rect(slider).height>=43.95&&within(rect(slider),rect(root),1),'조절 막대 크기');
      check(!stops.length&&!!find('.cn-play'),'재생·위치 선택');
      // A transparent KaTeX strut above a later fraction can intercept a drag
      // even if the drawing, slider and all the visible glyphs fit perfectly.
      const grab=find('.cn-grab');
      grab.scrollIntoView({block:'center',behavior:'instant'});
      const area=rect(grab);
      const xs=[.03,.12,.21,.3,.4,.5,.6,.7,.79,.88,.97];
      const ys=[.04,.22,.42,.58,.68,.78,.85,.92,.97];
      for(const u of xs)for(const v of ys){
        const x=area.left+area.width*u,y=area.top+area.height*v;
        if(y<=0||y>=innerHeight)continue;
        const receiver=document.elementFromPoint(x,y);
        check(grab.contains(receiver),'그림 위 터치 가림 '+u+' / '+v+' '+receiver?.tagName);
      }
      const a=rect(root.closest('.ex-reading,.ed-grid>.cn-unit')),v=rect(root),c=rect(find('.cn-core'));
      check(Math.max(Math.abs(a.left-v.left),Math.abs(a.right-v.right),Math.abs(c.left-v.left),Math.abs(c.right-v.right))<=1,'본문·장면 좌우 정렬');
    }else{
      check(stops.length===matches.length,'조건 수');
      check(stops[b.start].ariaPressed==='true','첫 조건');
    }
    const stable=()=>check(Math.abs(rect(root).height-baseHeight)<=1&&Math.abs(pos(handle)-top)<=1,'조건 전환 중 단락 이동');
    const sync=val=>{
      if(!root.dataset.sync)return;
      for(const peer of document.querySelectorAll('figure[data-sync][data-section]')){
        if(peer.dataset.section!==sid||peer.dataset.sync!==root.dataset.sync)continue;
        const v=s?+peer.querySelector('.cn-track input').value:peer.querySelector('[aria-pressed=true]')?.textContent;
        check(v===val,'같은 조건 유지');
      }
    };
    function expected(t,exact){
      const row=structuredClone(exact||matches[0].marks);
      if(!exact){
        let r=s.rows.findIndex(v=>v[0]>=t);
        const a=s.rows[r-1],z=s.rows[r],f=(t-a[0])/(z[0]-a[0]);
        for(let j=0;j<s.fields.length;j++){
          const [m,p,k]=s.fields[j];
          const v=a[j+1]+f*(z[j+1]-a[j+1]);
          if(k===undefined)row[m][p]=v;else row[m][p][k]=v;
        }
      }
      if(s?.display){
        const [lo,hi,places,unit]=s.display;
        const text=String(+((lo+(hi-lo)*t/s.at.at(-1)).toFixed(places))).replace('-','−')+unit;
        check(find('.cn-reading').textContent===text&&slider.getAttribute('aria-valuetext')?.startsWith(text+' · '),'조절값 읽기');
        if(s.read)row.find(n=>n[1]===s.read)[4]=text;
      }
      return [...b.base,...row];
    }
    const equation=find('.cn-eq');
    const copy=find('.cn-statement');
    out.id=sid+'/'+b.title;
    out.terms=0;
    for(const text of list('.cn-statement [data-ref]')){
      const tag=text.dataset.ref;
      const t=find('.cn-term[data-ref="'+tag+'"]'),note=t.querySelector('button.ev-note');
      const latex=el=>el.querySelector('annotation')?.textContent?.replace(/^\\displaystyle /,'');
      check(!!latex(t)&&latex(t)===latex(text),'본문과 식의 기호 '+tag);
      check(text.textContent.startsWith(note.textContent+' '),'본문과 항 이름 '+tag);
      for(const el of [t,note,text]){
        check(within(rect(el),rect(root),1),'항 이탈 '+tag);
      }
      out.terms++;
    }
    for(const el of list('button')){
      if(!rect(el).height)continue;
      out.minTarget=Math.min(out.minTarget,rect(el).width,rect(el).height);
      check(rect(el).width>=43.95&&rect(el).height>=43.95&&within(rect(el),rect(root),1),'조작 크기 '+el.textContent);
    }
    for(const [j,f] of matches.entries()){
      i=j;
      await landmark(j);
      out.states++;
      if(s)check(+slider.value===s.at[j],'현재 위치');else check(stops[j].ariaPressed==='true'&&stops[j].textContent===f.value,'현재 선택');
      check(svg.getAttribute('aria-label')===mode.name+' · '+b.control+' '+f.value+' · '+f.alt,'그림 설명');
      if(!/[$*]/.test(f.note))check(find('.cn-answer').textContent===f.note,'조건의 결론');
      for(const t of list('.cn-term[data-ref]')){
        const tag=t.dataset.ref,key='[data-part="'+tag;
        check(!!find(key+'"]')&&find(key+'-label"]')?.textContent===t.querySelector('.ev-note').textContent,'그림과 식의 같은 이름 '+tag);
        t.dispatchEvent(new PointerEvent('pointerover',{bubbles:true,pointerType:'mouse'}));
        check(list('[data-shared]').length===4,'문장·항·도형·이름 강조 '+tag);
        root.querySelector('.cn-art').dispatchEvent(new PointerEvent('pointerover',{bubbles:true,pointerType:'mouse'}));
        if(window.PointerEvent){
          const tap=el=>el.dispatchEvent(new PointerEvent('click',{bubbles:true,pointerType:'touch',detail:1}));
          tap(find('.cn-statement [data-ref="'+tag+'"]'));
          check(t.hasAttribute('data-shared')&&list('[data-shared]').length===4,'본문에서 짚기 '+tag);
          tap(find(key+'-label"]'));
          check(list('[data-shared]').length===0,'그림에서 강조 해제 '+tag);
        }
      }
      sync(s?s.at[j]:f.value);
      marks(expected(s?.at[j],f.marks));
      stable();
      const height=innerWidth<=320?568:innerWidth<=390?700:innerHeight;
      const intervals=[svg,copy,equation].map(rect),start=Math.min(...intervals.map(r=>r.top)),end=Math.max(...intervals.map(r=>r.bottom));
      const middle=(rect(copy).top+rect(copy).bottom)/2;
      check(height-end+start>=64&&start>=middle-height/2-1&&end<=middle+height/2+1,'문장 가운데에서 그림·식 함께 보기');
      out.heights.push(Math.round(end-start));
    }
    if(s){
      const samples=new Set();
      for(let j=1;j<s.at.length;j++){
        const a=s.at[j-1],z=s.at[j];
        samples.add(a+1);samples.add(z-1);
        const n=full?12:2;
        for(let k=1;k<n;k++)samples.add(Math.round(a+k*(z-a)/n));
      }
      for(const tick of samples){
        if(s.at.includes(tick))continue;
        i=tick;await choose(i);
        const span=s.between[s.at.findIndex(k=>k>i)-1];
        check(+slider.value===i&&svg.getAttribute('aria-label')?.endsWith(' · '+span.alt),'중간 위치 설명');
        if(!/[$*]/.test(span.note))check(find('.cn-answer').textContent===span.note,'중간 조건의 결론');
        marks(expected(i));
        sync(i);stable();out.instants++;
      }
    }
    await landmark(b.start);
    check(svg.innerHTML===entry,'첫 그림으로 복귀');
    return out;
  }
  async function choose(n){
    set.call(slider,String(n));slider.dispatchEvent(new Event('input',{bubbles:true}));await Promise.resolve();
  }
  async function checkTrace(f){
    const switcher=find('.ex-trace');
    const t=b.trace;
    if(!f.trace.length){
      check(switcher.getAttribute('aria-disabled')==='true','길이가 없는 추적 구간');
      return;
    }
    const initial=svg.cloneNode(true);
    switcher.click();await Promise.resolve();
    check(+slider.value===t.start&&switcher.getAttribute('aria-pressed')==='true','시간 따라가기');
    if(t.caption)check(find('figcaption').textContent===t.caption,'추적 장면과 캡션');
    for(const target of list('button,input')){
      const rect=target.getBoundingClientRect();
      if(!rect.width&&target.matches('.ex-play'))continue;
      check(rect.width>=43.99&&rect.height>=43.99&&within(rect,root.getBoundingClientRect(),1),'추적 중 조작 영역');
    }
    const faces=f.marks.filter(x=>t.areas.includes(x[1]));
    const rest=f.marks.filter(x=>!t.areas.includes(x[1])&&!t.hide.includes(x[1]));
    const N=f.trace.length;
    const visits=full?Array.from({length:N},(_,j)=>j):new Set([0,t.start,N-1,...t.stops.map(s=>s.index)]);
    for(const j of visits){
      await choose(j);
      out.instants++;
      const row=f.trace[j],a=find('.ex-tool label strong');
      check(+root.dataset.instant===j&&+root.dataset.state===i&&a.textContent===row.value,'추적 좌표');
      const note=t.notes?t.notes[row.note]:row.note;
      const expected=b.modes[m].name+' · '+b.control+' '+f.value+' · '+f.alt+' · '+t.control+' '+row.value+' · '+note;
      check(!!note&&svg.getAttribute('aria-label')===expected&&slider.getAttribute('aria-valuetext').endsWith(row.value)
            &&find('.ex-result').textContent.endsWith(note),'추적 설명');
      check(+svg.querySelector('clipPath rect').getAttribute('width')===row.x,'추적 마스크 위치');
      const filled=svg.querySelectorAll('g[data-lens=elapsed] polygon');
      check(filled.length===faces.length&&faces.every((s,k)=>{
        const ref=filled[k].parentElement.getAttribute('clip-path');
        return filled[k].getAttribute('points')===s[2].join(' ')&&ref==='url(#'+svg.querySelector('clipPath').id+')';
      }),'누적 면적 경계');
      let n=0;
      const current=row.marks||t.layout.map(mark=>mark.map(cell=>cell===null?row.fields[n++]:cell));
      if(t.layout)check(row.fields.length===n,'추적 열 수');
      marks([...b.base,...rest,...current]);
      check(root.scrollWidth<=root.clientWidth+1,'따라갈 때 가로 넘침');
    }
    for(const [j,s] of t.stops.entries()){
      list('.ex-stops button')[j].click();await Promise.resolve();
      check(+slider.value===s.index,'추적 대표 지점 '+s.label);
      out.stops++;
    }
    switcher.click();await Promise.resolve();
    check(+slider.value===i&&initial.isEqualNode(svg),'추적 취소 후 앞 조건 그대로');
  }
  // A removed and restored dash or data-part can change attribute order.
  // Preserve tag, attributes, values, text and child order in the comparison.
  const start=svg.cloneNode(true);
  for(m=0;m<b.modes.length;m++){
    const mode=b.modes[m],N=mode.frames.length;
    out.modes++;
    if(b.modes.length>1){
      const tab=list('.ex-modes button')[m];
      const before=slider.value;
      tab.click();await Promise.resolve();
      check(tab.getAttribute('aria-pressed')==='true'&&slider.value===before,'조건 전환 시 조절값 보존');
    }
    let low=Infinity,high=0;
    for(const button of list('button,input')){
      const rect=button.getBoundingClientRect();
      out.minTarget=Math.min(out.minTarget,rect.width,rect.height);
      check(rect.width>=43.99&&rect.height>=43.99,'44px 조작 크기 '+button.textContent);
      check(within(rect,root.getBoundingClientRect(),1),'조작 영역 잘림');
    }
    for(const [j,s] of mode.stops.entries()){
      i=s.index;
      list('.ex-stops button')[j].click();await Promise.resolve();
      check(+slider.value===i&&list('.ex-stops button')[j].getAttribute('aria-pressed')==='true','대표 지점 '+s.label);
      out.stops++;
    }
    const indices=full?Array.from({length:N},(_,k)=>k):new Set([0,N-1,b.start,...mode.stops.map(s=>s.index)]);
    for(i of indices){
      await choose(i);out.states++;
      const f=mode.frames[i];
      check(+root.dataset.state===i&&+root.dataset.condition===m,'슬라이더와 그림 불일치');
      check(svg.getAttribute('aria-label')===mode.name+' · '+b.control+' '+f.value+' · '+f.alt&&slider.getAttribute('aria-valuetext')===mode.name+' · '+f.value,'상태 대체 설명');
      check(find('.ex-tool label strong')?.textContent===f.value&&find('.ex-result[role=status]').textContent.endsWith(f.note),'변경 조건과 그 이유');
      check(document.documentElement.scrollWidth<=innerWidth+1&&root.scrollWidth<=root.clientWidth+1,'가로 넘침');
      marks([...b.base,...f.marks]);
      if(b.trace)await checkTrace(f);
      const height=root.getBoundingClientRect().height;
      low=Math.min(low,height);high=Math.max(high,height);
    }
    out.heights.push(+(high-low).toFixed(2));
  }
  find('.ex-reset').click();await Promise.resolve();
  check(slider.value===String(b.start)&&root.dataset.condition==='0'&&svg.isEqualNode(start),'원래 상태 복구');
  out.minText=+out.minText.toFixed(2);
  return out;
}

async function audit(page,width,full=false){
  const reports=[];
  for(const lab of await page.locator('.ex-lab:visible').all()){
    const report=await lab.evaluate(sweep,full);
    const where=width+'px '+report.id+' · ';
    const s=lab.locator('.ex-track input'),primary=lab.locator('.ex-reset');
    const click=async l=>width<=390?l.tap():l.click();
    await s.press('Home');
    assert.equal(await s.inputValue(),'0',where+'처음');
    await s.press('ArrowRight');assert.equal(await s.inputValue(),'1',where+'키보드 증가');
    await click(lab.locator('.ex-minus'));assert.equal(await s.inputValue(),'0',where+'단추 감소');
    await click(lab.locator('.ex-plus'));assert.equal(await s.inputValue(),'1',where+'단추 증가');
    await s.press('End');assert.equal(await s.inputValue(),await s.getAttribute('max'),where+'끝');
    await s.press('ArrowLeft');assert.equal(+await s.inputValue(),Number(await s.getAttribute('max'))-1,where+'키보드 감소');
    await click(primary);
    const initial=await s.inputValue();
    if(await lab.locator('.ex-trace').count()){
      await click(lab.locator('.ex-trace'));
      await s.press('End');
      await s.press('ArrowLeft');
      assert.equal(+await s.inputValue(),Number(await s.getAttribute('max'))-1,where+'추적 한 칸');
      await click(lab.locator('.ex-trace'));
      assert.equal(await s.inputValue(),initial,where+'추적 전 상태');
    }
    const opt=lab.locator('.ex-stops button'),count=await opt.count();
    const dest=await opt.nth(0).getAttribute('aria-pressed')==='true'?count-1:0;
    const hit=opt.nth(dest);
    await click(hit);assert.equal(await hit.getAttribute('aria-pressed'),'true',where+'대표 조건 선택');
    assert.notEqual(await s.inputValue(),initial,where+'대표 지점 변화');
    const switches=lab.locator('.ex-modes button');
    if(await switches.count()>1){
      const at=await s.inputValue();await click(switches.nth(1));
      assert.equal(await switches.nth(1).getAttribute('aria-pressed'),'true',where+'조건 전환');
      assert.equal(await s.inputValue(),at);
    }
    await click(primary);assert.equal(await s.inputValue(),initial,where+'처음 값 복구');
    report.input=width<=390?'touch+key':'click+key';
    reports.push(report);
    assert.deepEqual(Object.keys(report.problems),[],where+JSON.stringify(report.problems).slice(0,260));
  }
  return reports;
}
module.exports={sweep,audit};
