#!/usr/bin/env node
// Optional browser checks. Run in a folder where Playwright is already available.
const fs=require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url');
const assert=require('node:assert/strict');
const auditMotion=require('./vector-audit.cjs');
const files=process.argv.slice(2);
if(!files.length){console.error('node check-browser.cjs lesson.html [more.html]');process.exit(2)}
let chromium;
try{({chromium}=require(require.resolve('playwright',{paths:[process.cwd(),__dirname]})))}
catch{console.error('Playwright를 찾지 못했습니다. 기존 브라우저에서 검토 절차를 따르세요.');process.exit(2)}

// Executed in the offline page. Validate every authored step, including a
// non-default branch, instead of inferring its layout from the opening pair.
async function validateSteps(player){
  const choose=player.querySelector('.ev-choose'),stage=player.querySelector('.ev-stage');
  const slider=player.querySelector('input[type=range]'),start=choose.value,startTime=slider.value;
  const set=(node,value,event)=>{node.value=value;node.dispatchEvent(new Event(event,{bubbles:true}))};
  const issues=[],title=player.getAttribute('aria-label');
  for(let i=0;i<choose.length;i++){
    const report=msg=>issues.push([title,i+1,msg]);
    set(choose,i,'change');
    await Promise.resolve();
    if(choose.selectedIndex!==i||!stage.querySelector('.ev-track'))report('이동 경로 없음');
    const rows=[...stage.querySelectorAll('.ev-line,.ev-given')];
    for(const row of rows){
      const bounds=stage.getBoundingClientRect();
      if(row.querySelector('.katex-error')||!row.querySelector('.ev-r .katex')||!row.querySelector('.ev-l .katex'))
        report('KaTeX 조판 오류');
      for(const piece of row.querySelectorAll('.ev-frag>.katex,.ev-sign')){
        const r=piece.getBoundingClientRect();
        if(!r.width||!r.height||r.left<bounds.left-1||r.right>bounds.right+1)report('부분식 잘림');
        if(piece.matches('.katex')&&parseFloat(getComputedStyle(piece).fontSize)<15.99)
          report('큰 묶음을 나누거나 우변 항 사이에 \\evcut을 넣으세요.');
      }
    }
    const axis=row=>row.querySelector('.ev-sign').getBoundingClientRect().x;
    if(Math.abs(axis(rows[0])-axis(rows.at(-1)))>2)report('등호 정렬 확인');
    for(const t of [250,500,750]){
      set(slider,t,'input');
      const tokens=[...stage.querySelectorAll('.ev-token,.ev-vanish')]
        .filter(n=>+getComputedStyle(n).opacity>.01);
      if(!tokens.some(n=>n.classList.contains('ev-token')))report(t/10+'% 이동 항 없음');
      const rects=tokens.map(n=>n.getBoundingClientRect());
      if(rects.some((a,j)=>rects.slice(j+1).some(b=>
        Math.min(a.right,b.right)-Math.max(a.left,b.left)>1&&
        Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>1)))report(t/10+'% 이동 항 겹침');
    }
  }
  set(choose,start,'change');await Promise.resolve();set(slider,startTime,'input');
  return issues;
}
(async()=>{
const options=process.env.BROWSER_PATH?{executablePath:process.env.BROWSER_PATH}:
  fs.existsSync(chromium.executablePath())?{}:{channel:'chrome'};
const browser=await chromium.launch(options);
try{
  for(const file of files){
    for (const width of [320,390,768,1280,1440]){
      const page=await browser.newPage({offline:true,viewport:{width,height:width<=390?844:900},
        isMobile:width<=390,hasTouch:width<=390,reducedMotion:'reduce'});
      page.setDefaultTimeout(3200);
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())});
      await page.goto(pathToFileURL(path.resolve(file)).href);
      if(errors.length)throw Error(errors.join('\n'));
      await page.locator('h1').first().waitFor();
      await page.evaluate(async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))});
      if(await page.locator('.dg-shell').count()){
        const checkDg=async(phase)=>{
          const bad=await page.evaluate(()=>{
            const out=[],r=document.documentElement;
            if(r.scrollWidth>r.clientWidth+1)out.push('페이지 너비 초과 '+r.scrollWidth+' / '+r.clientWidth);
            for(const e of document.querySelectorAll('.katex-error'))out.push('KaTeX 오류 '+e.textContent.slice(0,40));
            return out;
          });
          assert.deepEqual(bad,[],`${path.basename(file)} ${width}px ${phase}`);
        };
        await checkDg('진단 초기 화면');
        if(width===320||width===1280){
          // Clear any saved state from an earlier viewport run in the same context
          if(await page.locator('.dg-ghost-btn').count())await page.click('.dg-ghost-btn');
          // Trigger downward drill via "모름", test short-answer + unsure confidence toggle, and drive to completion
          let sawDrill=false, sawUnsureCorrect=false, sawShort=false;
          for(let step=0;step<25;step++){
            const st=await page.evaluate(()=>window.__DIAGNOSTIC__.getState());
            if(st.done)break;
            if(await page.locator('.dg-drill-banner').count())sawDrill=true;
            const probe=st.next.node.probe;
            if(step===0){
              await page.fill('#dg-note-field','개념 자체를 전혀 모르겠음');
              await page.click('.dg-dk-btn');
            }
            else if(step%2===1){
              if(step===1){
                await page.click('.dg-conf-btn.is-unsure');
                sawUnsureCorrect=true;
              }
              if(probe.kind==='short'){
                sawShort=true;
                await page.fill('.dg-short-input',String(probe.answer));
                await page.click('.dg-short-form button[type="submit"]');
              }else{
                await page.locator('.dg-opt').nth(probe.correct).click();
              }
              await page.click('.dg-next-btn');
            }else{
              await page.click('.dg-dk-btn');
            }
          }
          assert.ok(sawDrill,`${path.basename(file)} 하향 선수 드릴 배너 미표시`);
          assert.ok(sawUnsureCorrect,`${path.basename(file)} 확신도(헷갈림) 토글 미확인`);
          await page.locator('.dg-map').waitFor();
          await page.fill('#dg-overall-note','기초 용어부터 천천히 설명 부탁');
          // Verify copy button works even on file:// without opening details
          await page.click('.dg-actions .dg-primary-btn');
          const copyLabel=await page.locator('.dg-actions .dg-primary-btn').textContent();
          assert.ok(copyLabel.includes('복사 완료'),`${path.basename(file)} file:// JSON 복사 버튼 실패: ${copyLabel}`);
          // Verify localStorage persistence across reload
          await page.reload();
          await page.locator('.dg-map').waitFor();
          await checkDg('진단 결과 화면');
          const prof=await page.evaluate(()=>window.__DIAGNOSTIC__.getState().profile);
          assert.ok(prof&&prof.version===3&&prof.nodes&&Array.isArray(prof.frontier),`${path.basename(file)} learner-profile v3 생성 오류`);
          assert.ok(prof.coverage&&prof.coverage.tracks_covered===prof.coverage.tracks_total,`${path.basename(file)} 전 트랙 직접 커버리지 미달`);
          assert.ok(Array.isArray(prof.needs_deeper_drill)&&Array.isArray(prof.high_confidence_misconceptions),`${path.basename(file)} v3 필드 누락`);
          assert.ok(Array.isArray(prof.learner_notes)&&prof.learner_notes.length===1&&prof.overall_note==='기초 용어부터 천천히 설명 부탁',`${path.basename(file)} 학습자 자유 메모 누락`);
          const unsureNode=prof.history.find(h=>h.outcome==='correct_unsure')?.node;
          if(unsureNode)assert.notEqual(prof.nodes[unsureNode].status,'mastered',`${path.basename(file)} 헷갈림 정답이 mastered로 승격됨`);
          // On desktop, also test click-to-verify an inferred node directly from the Knowledge Map
          if(width===1280 && await page.locator('.dg-node.dg-inferred').count()){
            const beforeAns=prof.answered;
            await page.locator('.dg-node.dg-inferred').first().click();
            await page.locator('.dg-track-banner').waitFor();
            await page.click('.dg-dk-btn');
            await page.locator('.dg-map').waitFor();
            const profAfter=await page.evaluate(()=>window.__DIAGNOSTIC__.getState().profile);
            assert.equal(profAfter.answered,beforeAns+1,`${path.basename(file)} 지도 클릭 직접 검증 미반영`);
          }
          await page.click('.dg-ghost-btn');
          console.log(path.basename(file),width+'px · 진단 v3 완료 · 트랙',prof.coverage.tracks_covered+'/'+prof.coverage.tracks_total,'· 문항',prof.answered,'개 · 단답확인',sawShort?'O':'-');
        }
        assert.deepEqual(errors,[]);
        await page.close();
        continue;
      }
      if(await page.locator('.cn-passage').count()){
        const reports=await page.locator('.cn-passage').count();
        const counts=[];
        for(let i=0;i<reports;i++){
          const result=await page.locator('.cn-passage').nth(i).evaluate(require('./check-scenes.cjs').sweep,true);
          if(Object.keys(result.near).length)console.warn(width+'px',result.id,Object.keys(result.near).join(', '));
          assert.deepEqual(result.problems,{},width+'px '+result.id+' '+JSON.stringify(result.problems));
          counts.push(result);
        }
        const sum=k=>counts.reduce((acc,x)=>acc+x[k],0);
        console.log(path.basename(file),width+'px · 연결 문단',reports,'개 · 항',sum('terms'),'개 · 조건',sum('states'),'개');
        await page.evaluate(()=>{document.activeElement?.blur();window.scrollTo(0,0)});
      }
      if(await page.locator('.ex-lab:visible').count()){
        const reports=await require('./check-scenes.cjs').audit(page,width);
        console.log(path.basename(file),width+'px · 시각 실험',reports.length,'개 · 대표 상태와 추적, 되돌리기 통과');
        await page.evaluate(()=>{document.activeElement?.blur();window.scrollTo(0,0)});
      }
      if(width===320){
        const result=await page.evaluate(auditMotion);
        if(result){
          for(const key of ['overlap','clip','jumps','empty','missing'])assert.deepEqual(result[key],{},key);
          console.log(path.basename(file),'· Manim',result.steps,'단계',result.beats,'동작',result.poses,'프레임 검사');
        }
      }
      const assertPage=async()=>{
        const issues=await page.evaluate(()=>{
          const a=[];
          // Mobile Chrome can increase innerWidth to match overflowing content.
          const root=document.documentElement;
          if(root.scrollWidth>root.clientWidth+1)a.push('페이지 너비 초과 '+root.scrollWidth+' / '+root.clientWidth);
          for(const e of document.querySelectorAll('.katex-error,img,.ann-eq,.ed-deriv-math,.ed-deriv-lhs,.ed-dpiece,.ed-stage,.ann-mobile-formula,.ed-p,.ev-inside,.ed-check-item,.ed-check-fb,.ed-deriv-why,.ed-num-toggle,.ev-bar,.ev-reveal>summary,th,td')){
            if(!e.getClientRects().length||e.closest('details:not([open]), [hidden]'))continue;
            if(e.matches('.katex-error')||(e.matches('img')&&!e.naturalWidth)||e.scrollWidth>e.clientWidth+3)
              a.push(e.className+' '+e.textContent.slice(0,50));
          }
          const previous=new Map();
          for(const el of document.querySelectorAll('.portable-plot text,.ev-coordinate text')){
            // Chromium can still report a scaled fallback layout for closed
            // details. All panels are opened and measured again below.
            if(!el.getClientRects().length||el.closest('details:not([open]), [hidden]'))continue;
            const scale=el.getScreenCTM()?.a;
            if(!scale||parseFloat(getComputedStyle(el).fontSize)*scale<11.9)a.push('그래프 글자 '+el.textContent);
            if(el.closest('.ev-coordinate')){
              const svg=el.ownerSVGElement,box=svg.getBoundingClientRect(),r=el.getBoundingClientRect();
              if(r.left<box.left-1||r.right>box.right+1||r.top<box.top-1||r.bottom>box.bottom+1)
                a.push('그림 밖 라벨 '+el.textContent);
              const seen=previous.get(svg)||[];
              for(const [p,t] of seen)
                if(Math.min(p.right,r.right)-Math.max(p.left,r.left)>1&&Math.min(p.bottom,r.bottom)-Math.max(p.top,r.top)>2)
                  a.push('그림 라벨 겹침 '+t+' / '+el.textContent);
              seen.push([r,el.textContent]);previous.set(svg,seen);
            }
          }
          if(document.querySelector('.ev-flight,.ev-tracing'))a.push('모션 감소 설정에서 움직임 발생');
          return a;
        });
        assert.deepEqual([...errors,...issues],[],file+' '+page.viewportSize().width+'px '+[...errors,...issues].join(', '));
      };
      await assertPage();
      if(width===390){
        // Count visible prose separately from worked expressions. This is
        // evidence for editing, never a reason to hide a required derivation.
        const crowded=await page.evaluate(()=>{
          const stop=document.querySelector('.ed-check-item')?.getBoundingClientRect().top??Infinity;
          const centres=[];
          for(const node of document.querySelectorAll('p.ed-p .katex,.ed-deriv-why .katex')){
            const box=node.getBoundingClientRect();
            if(!box.height||!box.width||box.top>=stop||
                node.closest('details:not([open]),[hidden],#appendix,.ed-byline,.ed-title-block,.ed-check-item'))continue;
            centres.push(box.top+box.height/2);
          }
          centres.sort((a,b)=>a-b);
          let first=0,peak=0,top=0;
          centres.forEach((point,i)=>{
            while(point-centres[first]>=innerHeight)first++;
            if(i+1-first>peak){peak=i+1-first;top=centres[first]}
          });
          const data=JSON.parse(document.getElementById('lesson-data')?.textContent||'{}');
          const panels=data.hero?.type==='model'
            ?[...document.querySelectorAll('.ev-coordinate-grid')][0]?.querySelectorAll('svg'):[];
          const paired=panels?.length>1;
          const figuresBelowFold=paired?[...panels].filter(svg=>{
            const r=svg.getBoundingClientRect();
            return r.top+r.height/2>innerHeight;
          }).length:0;
          const tallTables=[...document.querySelectorAll('table')].filter(t=>{
            const box=t.getBoundingClientRect();
            return box.height>=innerHeight*.9&&box.top<stop&&
              !t.closest('details:not([open]),[hidden],#appendix');
          }).map(t=>Math.round(t.getBoundingClientRect().top+scrollY));
          return {peak,at:Math.max(0,Math.floor(top+scrollY-12)),figuresBelowFold,tallTables};
        });
        console.log(file+' · 390px 본문·전개 해설 한 화면 최대 '+crowded.peak+'식'+
          (crowded.peak>=12?' · 위에서 약 '+crowded.at+'px 부근의 반복을 읽어 보세요.':''));
        if(crowded.figuresBelowFold)console.log('첫 비교 그림 중 '+crowded.figuresBelowFold+
          '개의 중심이 첫 화면 아래에 있습니다. 같은 축에 겹치거나 첫 장면을 한 관계로 줄여 보세요.');
        if(crowded.tallTables.length)console.log('휴대폰 한 화면에 가까운 긴 표 · 위에서 약 '+
          crowded.tallTables.join(', ')+'px · 비교할 차이를 그림이나 한 줄에 남기고 나머지는 펼치도록 검토하세요.');
      }
      const controls=await page.locator('details.ev-reveal>summary,button.ev-word,button.ev-values-switch').all();
      const expanded=c=>c.evaluate(el=>el.tagName==='SUMMARY'?el.parentElement.open:el.getAttribute('aria-expanded')==='true');
      const settle=()=>page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))));
      if(width===1280){
        // The first reading pass must work with a pointer as well as a tap.
        // Put a word near the bottom and actually cross the gap to its note.
        const word=page.locator('.ed-front > .ev-term > p .ev-word:visible').first();
        if(await word.count()){
          const tip=word.locator('xpath=../..').locator(':scope > .ev-preview');
          await page.mouse.move(1,1);
          await word.evaluate(e=>scrollBy({top:e.getBoundingClientRect().top-innerHeight+72,behavior:'instant'}));
          await settle();
          const w=await word.boundingBox();
          await page.mouse.move(w.x+w.width/2,w.y+w.height/2);
          await settle();
          const r=await tip.boundingBox();
          assert(r&&r.x>=0&&r.y>=0&&r.x+r.width<=width+1&&r.y+r.height<=page.viewportSize().height+1,
            file+' 용어 풀이가 화면 안에 나타나지 않습니다.');
          await page.mouse.move(r.x+14,r.y+12,{steps:10});
          await settle();
          assert(await tip.isVisible()&&await tip.evaluate(e=>e.matches(':hover')),
            file+' 용어에서 풀이로 옮기는 동안 설명이 닫힙니다.');
          await page.keyboard.press('Escape');
          await settle();
          assert(!await tip.isVisible(),file+' Esc로 용어 풀이를 닫을 수 없습니다.');
          await page.mouse.move(1,1);
          await page.keyboard.press('Escape');
          await word.hover();
          await settle();
          assert(await tip.isVisible(),file+' Esc 직후 다른 위치에서 용어로 곧장 이동하면 풀이가 나타나지 않습니다.');
          await page.keyboard.press('Escape');
          await page.mouse.move(w.x+w.width/2+1,w.y+w.height/2);
          await settle();
          assert(!await tip.isVisible(),file+' 닫은 낱말 위에서 뜻풀이가 다시 열렸습니다.');
          await page.mouse.move(1,1);
        }
      }
      for(const c of controls){
        assert.equal(await expanded(c),false,'보충은 기본 접힘');
        assert(await c.isVisible(),'상위 설명을 연 뒤 하위 질문을 찾을 수 없습니다.');
        if(width===390)await c.tap();else await c.press('Enter');
        assert.equal(await expanded(c),true,'설명 열기 실패');
        await page.mouse.move(2,2);
        await c.press('Escape');
        assert.equal(await expanded(c),false,'한 단계 접기 실패');
        assert(await c.evaluate(e=>document.activeElement===e),'설명으로 돌아오는 초점이 사라졌습니다.');
        await c.press('Space');
        assert.equal(await expanded(c),true,'설명 다시 열기 실패');
      }
      await settle();
      await assertPage();
      for(const image of await page.locator('.ev-image').all()){
        const box=image.locator('.ev-image-crop'), img=box.locator('img');
        const canZoom=await img.evaluate(e=>e.naturalWidth>e.clientWidth*1.05);
        const toggle=image.locator('button.ev-image-action');
        assert.equal(await toggle.count(),Number(canZoom),'축소된 그림의 확대 버튼을 확인하세요.');
        if(!canZoom)continue;
        const before=await img.evaluate(e=>e.clientWidth);
        if(width===390)await img.tap();else await toggle.press('Enter');
        await settle();
        assert.equal(await toggle.getAttribute('aria-expanded'),'true');
        assert(await img.evaluate((e,w)=>e.clientWidth>w,before),'확대 시 그림 크기');
        assert(await box.evaluate(e=>document.activeElement===e),'그림 탐색 초점');
        await assertPage();
        await box.press('Escape');
        await settle();
        assert.equal(await toggle.getAttribute('aria-expanded'),'false');
        assert(await toggle.evaluate(e=>document.activeElement===e),'그림에서 돌아오는 초점');
        assert.equal(await img.evaluate(e=>e.clientWidth),before);
      }
      const mismatches=await page.evaluate(()=>{
        const data=JSON.parse(document.querySelector('#lesson-data').textContent);
        const walk=items=>items.flatMap(b=>[b,...walk(b?.blocks||b?.more||[])]);
        const all=walk([data.hero,...data.sections.flatMap(s=>s.blocks)]).filter(Boolean);
        const plots=all.filter(b=>b.type==='plot');
        const comparisons=all.filter(b=>b.type==='compare');
        const svg=[...document.querySelectorAll('.portable-plot>svg')];
        const bad=[];
        const models=all.filter(b=>b.type==='model');
        const frames=[...document.querySelectorAll('.ev-coordinate')];
        if(models.length!==frames.length)bad.push('원리 그림 개수');
        for(const [i,b] of models.entries()){
          const frame=frames[i], panels=frame.querySelectorAll('svg');
          if(panels.length!==b.panels.length||new Set([...panels].map(s=>s.getAttribute('viewBox'))).size!==1)
            bad.push('그림 개수 또는 축척 불일치');
          if([...panels].some(s=>!s.getAttribute('aria-label')||!s.getBoundingClientRect().width))bad.push('그림 설명 또는 크기');
          const slider=frame.querySelector('input');
          if(!!slider!==!!b.probe||(b.probe&&+slider.value!==b.probe.start))bad.push('그림 조절 초깃값');
        }
        for(const table of document.querySelectorAll('.portable-table[data-layout="matrix"]')){
          if(getComputedStyle(table).display!=='table'||table.querySelector('thead').getBoundingClientRect().width<2||
            table.querySelector('td')&&getComputedStyle(table.querySelector('td')).display!=='table-cell')
            bad.push(table.getAttribute('aria-label')+' 행·열 대응을 보존하세요.');
        }
        const bars=[...document.querySelectorAll('.ev-compare')];
        if(comparisons.length!==bars.length)bad.push('비교 그림 개수');
        const terms=all.filter(b=>b.term);
        if(terms.length!==document.querySelectorAll('.ev-word').length)bad.push('용어 연결 개수');
        for(const [i,b] of comparisons.entries()){
          const values=b.items.map(r=>r.value);
          const range=Math.max(0,...values)-Math.min(0,...values)||1;
          const rows=bars[i].querySelectorAll('.ev-bar'), numbers=bars[i].querySelectorAll('.ev-bar-value');
          if(rows.length!==values.length||numbers.length!==values.length)bad.push('비교 행 수');
          for(const [j,v] of values.entries()){
            const rail=rows[j].querySelector('.ev-scale');
            const bar=rail.querySelector('b').getBoundingClientRect(),zero=rail.querySelector('i').getBoundingClientRect().left;
            const target=Math.abs(v)/range*rail.getBoundingClientRect().width;
            if(!rail.clientWidth||!numbers[j].getClientRects().length||Math.abs(bar.width-target)>1||Math.abs((v<0?bar.right:bar.left)-zero)>1||numbers[j].textContent!==v+' '+b.unit)
              bad.push('막대 위치·길이 또는 값 '+b.items[j].name);
          }
        }
        if(plots.length!==svg.length)bad.push('그래프 개수');
        for(const [i,b] of plots.entries()){
          const notes=svg[i].closest('.portable-plot').querySelectorAll('.ev-series-notes dt');
          const sources=b.series.filter(s=>s.note);
          if(notes.length!==sources.length||sources.some((s,j)=>
            notes[j].textContent!==s.name||!notes[j].nextElementSibling?.getClientRects().length||
            !notes[j].nextElementSibling?.textContent?.trim()))bad.push(b.title+' 계열별 계산 설명');
          const figure=svg[i];
          for(const [attr,original] of [['coordinate',t=>b.x[+t.dataset.coordinate]],['level',t=>+t.dataset.level]]){
            const ticks=[...figure.querySelectorAll('text[data-'+attr+']')],axis=ticks.map(original);
            const shown=ticks.map(t=>Number(t.textContent));
            const range=Math.max(...axis)-Math.min(...axis);
            if(ticks.length<2||shown.length!==new Set(shown).size||shown.some((num,j)=>
              !Number.isFinite(num)||Math.abs(num-axis[j])>Math.max(Number.MIN_VALUE,range/1000)))
              bad.push(b.title+' '+attr+' 눈금의 중복·반올림·누락을 확인하세요.');
          }
          const levels=[...(figure.querySelectorAll('text[data-level]'))].map(t=>
            [+t.dataset.level,+t.getAttribute('y')]).sort((a,b)=>a[0]-b[0]);
          if(levels.length<2||levels.slice(1).some((v,j)=>(v[1]-levels[j][1])*(b.yDirection==='down'?1:-1)<=0))
            bad.push(b.title+' 세로축 방향을 확인하세요.');
          const marks=[...svg[i].querySelectorAll('g[data-mark-index]')];
          if(marks.length!==(b.markers||[]).length)bad.push(b.title+' 강조점 수');
          const grid=svg[i].querySelector('line[x1][x2]'), x0=+grid.getAttribute('x1'), x1=+grid.getAttribute('x2');
          if(b.mode==='dots'){
            if(figure.querySelector('path,polyline'))bad.push(b.title+' 독립 표본 사이에 연결선이 있습니다.');
            for(const [k,s] of b.series.entries()){
              const dots=[...figure.querySelectorAll('[data-sample="'+k+'"]')];
              if(dots.length!==s.values.length||dots.some((el,j)=>{
                const fraction=(b.x[j]-b.x[0])/(b.x.at(-1)-b.x[0]);
                const pos=el.getBBox(),cx=el.tagName==='polygon'?el.transform.baseVal.getItem(0).matrix.e:pos.x+pos.width/2;
                return !Number.isFinite(cx)||Math.abs(cx-(x0+fraction*(x1-x0)))>.01;
              }))bad.push(b.title+' · '+s.name+' 표본의 개수·좌표가 자료와 다릅니다.');
            }
          }
          for(const [q,g] of marks.entries()){
            const j=+g.dataset.markIndex, dots=[...g.querySelectorAll('circle')];
            const expected=x0+(x1-x0)*(b.x[j]-b.x[0])/(b.x.at(-1)-b.x[0]);
            if(b.markers?.[q]!==j||dots.some(c=>Math.abs(+c.getAttribute('cx')-expected)>1e-6)
              ||dots.reduce((n,c)=>n+Number(c.dataset.traces),0)!==b.series.filter(s=>s.values.length>j).length)
              bad.push(b.title+' 강조점 위치 또는 계열 수');
          }
        }
        return bad;
      });
      assert.deepEqual(mismatches,[]);
      if(width===390||width===320){
        for(const note of await page.locator('.ev-note:visible').all()){
          await note.focus();
          await page.locator('.ev-term-help .ev-help-math .katex').waitFor({timeout:2000});
          assert(await page.locator('.ev-term-help').evaluate(el=>{
            const b=el.getBoundingClientRect();
            return b.left>=0&&b.right<=innerWidth&&b.top>=0&&b.bottom<=innerHeight;
          }),'항 설명이 화면을 벗어났습니다.');
          await note.press('Escape');
          await page.locator('.ev-term-help').waitFor({state:'hidden'});
        }
      }
      for(const current of await page.locator(width<=390?'.ev-player':'.ev-player[data-structured]').all()){
          const disclosure=current.locator('xpath=parent::details[contains(@class,"ev-replay")]');
          const summary=disclosure.locator(':scope > summary');
          const closed=await disclosure.count()&&!await disclosure.evaluate(n=>n.open);
          if(closed)await summary.click();
          await current.waitFor({state:'visible'});
          await settle();
          assert.equal(await current.locator('.ev-line').count(),2);
          assert(await current.locator('.ev-tools').isHidden(),'동작 줄이기에서 자동 재생 조작을 감추세요.');
          assert.equal(await current.locator('.ev-token,.ev-dot').count(),0);
          await page.emulateMedia({reducedMotion:'no-preference'});
          const slider=current.locator('input[type=range]');
          await slider.waitFor();
          await slider.evaluate(el=>{el.value=450;el.dispatchEvent(new Event('input',{bubbles:true}))});
          await settle();
          assert.equal(await slider.inputValue(),'450');
          const pair=current.locator('.ev-pair-view');
          if(await pair.count()){
            assert.equal(await pair.getAttribute('aria-pressed'),'false');
            assert.deepEqual(await current.evaluate(auditMotion.verifyPlayer),[]);
            await pair.click();await settle();
            assert.equal(await slider.inputValue(),'450','비교 중 재생 위치가 달라졌습니다.');
          }
          assert.equal(await current.locator('.ev-line .ev-sign:visible').count(),2);
          if(await current.getAttribute('data-structured'))assert.deepEqual(await current.evaluate(validateSteps),[]);
          if(await pair.count()){
            await pair.click();await settle();
            assert.equal(await slider.inputValue(),'450');
            assert.equal(await current.locator('.ev-vector:visible').count(),1);
          }
          await page.emulateMedia({reducedMotion:'reduce'});
          await current.locator('.ev-tools').waitFor({state:'hidden'});
          if(closed)await summary.click();
      }
      const initialModels=[];
      const {probes,derivations}=await page.locator('#lesson-data').evaluate(el=>{
        const data=JSON.parse(el.textContent);
        const walk=items=>items.flatMap(b=>[b,...walk(b?.blocks||b?.more||[])]);
        const blocks=walk([data.hero,...data.sections.flatMap(s=>s.blocks)]);
        return {probes:blocks.filter(b=>b?.type==='model'&&b.probe).map(b=>b.probe),
          derivations:blocks.filter(b=>b?.type==='derive'&&b.numericLabel).map(b=>b.steps.map(s=>[s.op||'=',s.opNum||s.op||'=']))};
      });
      for(const model of await page.locator('.ev-coordinate:has(input[type=range])').all()){
        const slider=model.locator('input[type=range]'),grid=model.locator('.ev-coordinate-grid');
        const probe=probes[initialModels.length];
        initialModels.push([slider,await slider.inputValue()]);
        const count=Number(await slider.getAttribute('max'))+1;
        const states=new Set();
        // Inspect every discrete frame at the narrowest width, plus extremes on all devices.
        const indices=width===320?Array.from({length:count},(_,i)=>i):[0,Math.floor((count-1)/2),count-1];
        for(const j of new Set(indices)){
          if(!j)await slider.press('Home');
          else if(j===count-1)await slider.press('End');
          else await slider.fill(String(j));
          await settle();
          const label=model.locator('.ed-slider-label');
          assert.equal(await slider.inputValue(),String(j));
          assert.equal(await slider.getAttribute('aria-valuetext'),
            await label.locator('span').first().innerText()+' '+await label.locator('strong').innerText());
          assert.equal(await slider.getAttribute('aria-valuetext'),probe.label+' '+(probe.readouts?.[j]??probe.values[j]));
          if(probe.observations){
            const expected=probe.observations[j].replace(/([A-Za-zΑ-ω])_([A-Za-z0-9])(?![A-Za-z0-9_])/gu,'$1$2');
            assert.equal(await model.locator('.ev-observation').textContent(),expected,'조절값과 설명이 다릅니다.');
          }
          states.add(await grid.innerHTML());
          await assertPage();
        }
        if(width===320)assert(states.size>1,'조절해도 좌표 그림이 변하지 않습니다.');
      }
      for(const slider of await page.locator('.portable-plot input[type=range]').all()){
        const plot=slider.locator('xpath=ancestor::div[contains(@class,"portable-plot")]');
        const checkCoordinate=async()=>{
          const label=plot.locator('.ed-slider-label');
          const unit=await label.locator('span').first().innerText();
          const coordinate=await label.locator('strong').innerText();
          assert.equal(await slider.getAttribute('aria-valuetext'),unit+' '+coordinate,
            '축의 실제 좌표를 보조기기로 읽을 수 없습니다. 최신 템플릿으로 다시 생성하세요.');
        };
        await checkCoordinate();
        await slider.press('Home');
        await checkCoordinate();
        const start=await plot.locator('.ed-slider-label').innerText();
        await slider.press('End');
        await checkCoordinate();
        assert.notEqual(await plot.locator('.ed-slider-label').innerText(),start);
      }
      const switches=await page.locator('.ed-deriv-wrap:has(.ed-num-toggle input)').all();
      assert.equal(switches.length,derivations.length,'수치 전환 누락');
      for(const [index,wrap] of switches.entries()){
        const box=wrap.locator('.ed-num-toggle input'),ops=wrap.locator('.ed-deriv-eq');
        const verifyOps=async mode=>assert.deepEqual(await ops.allTextContents(),derivations[index].map(s=>s[mode]),
          '기호식과 수치식의 관계 기호를 확인하세요.');
        await verifyOps(0);
        await box.check();await settle();await verifyOps(1);
        await assertPage();
        // An intermediate width can have less usable space than a narrower
        // device where the left side of the equation already has its own line.
        if(width===390){
          for(const w of [360,375,412,390]){
            await page.setViewportSize({width:w,height:844});
            await settle();
            await assertPage();
            assert(await box.isChecked(),w+'px 너비 변경 뒤 수치 대입 상태가 사라졌습니다.');
          }
        }
        await box.uncheck();await settle();await verifyOps(0);
      }
      // Moving the page via keyboard must not move a math symbol under the
      // pointer left behind by the preceding checkbox click.
      await page.mouse.move(2,2);
      const group=page.locator('.math-group:visible').filter({has:page.locator('[data-ksym]')}).first();
      if(await group.count()){await group.focus();await group.press('Enter');await page.locator('.symbol-dock').waitFor();await group.press('Escape');await page.locator('.symbol-dock').waitFor({state:'hidden'})}
      const rows=page.locator('.ed-deriv-row:visible');
      const explorable=rows.filter({has:page.locator('.ed-deriv-math [data-ksym]')}).first();
      if(await explorable.count()){
        const ids=await explorable.locator('.ed-deriv-math [data-ksym]').evaluateAll(nodes=>[...new Set(nodes.map(n=>n.dataset.ksym))]);
        const selected=explorable.locator('.ed-deriv-math [data-active="true"]');
        await explorable.focus();
        await explorable.press('ArrowRight');
        await page.locator('.symbol-dock').waitFor();
        const first=await selected.getAttribute('data-ksym');
        assert(ids.includes(first),'풀이에서 해당 줄의 기호를 찾을 수 없습니다.');
        await explorable.press('ArrowLeft');
        if(ids.length>1)assert.notEqual(await selected.getAttribute('data-ksym'),first,'이전 기호로 이동 실패');
        assert(await explorable.evaluate(el=>document.activeElement===el),'기호를 볼 때 전개 줄에서 초점이 빠져나갔습니다.');
        await explorable.press('Escape');
        await page.locator('.symbol-dock').waitFor({state:'hidden'});
      }
      const targets=width<=390?await rows.all():await rows.first().all();
      for(const row of targets){
        const number=row.locator('.ed-deriv-stepno');
        if(width<=390){
          const box=await number.boundingBox();
          assert(box&&box.width>=24&&box.height>=24,'전개 줄 번호의 터치 영역이 작습니다.');
          await number.tap();
        }else await row.press('Enter');
        await settle();
        assert.equal(await row.getAttribute('aria-pressed'),'true','전개 줄 번호를 누르면 기호 대신 그 줄을 선택해야 합니다.');
      }
      const questions=await page.locator('.ed-check-item').all();
      const keys=await page.locator('#lesson-data').evaluate(el=>JSON.parse(el.textContent).checks?.map(c=>c.correct)??[]);
      assert.equal(questions.length,keys.length);
      for(const [index,q] of questions.entries()){
        const radios=q.locator('input[type=radio]');
        const n=await radios.count();
        assert(n>=2);
        for(const choice of [...Array(n).keys()].filter(j=>j!==keys[index]).concat(keys[index])){
          await radios.nth(choice).press('Space');
          if(choice===keys[index]){
            await q.locator('.ed-check-fb:not(.is-wrong)').waitFor();
          }else{
            const link=q.locator('.is-wrong a');await link.waitFor();
            assert.equal(await page.locator(await link.getAttribute('href')).count(),1);
          }
          await assertPage();
        }
      }
      await assertPage();
      for(const c of [...controls].reverse()){
        await c.press('Escape');
        assert.equal(await expanded(c),false,width+'px 접기 실패 '+await c.innerText());
      }
      await settle();
      for(const [slider,start] of initialModels)assert.equal(await slider.inputValue(),start,'그림 초기 상태 복구');
      await assertPage();
      await page.close();
    }
    console.log(path.basename(file),'· Chrome 320/390/768/1280/1440 · 오프라인 화면과 조작 통과');
  }
}finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
