  // Temporary cloud diagnostic only. Keep original assertions and clicks intact.
  const readFit = async (trial,phase,move='none') => {
    const sample = await evaluate(`(async()=>{
      const e=document.querySelector('#smFit');
      const frame=()=>new Promise(done=>requestAnimationFrame(()=>done()));
      if ('${move}'==='settled') {await frame();await frame();}
      if ('${move}'==='center') {e.scrollIntoView({block:'center',inline:'nearest'});await frame();await frame();}
      if ('${move}'==='nearest') e.scrollIntoView({block:'nearest',inline:'nearest'});
      const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2,h=document.elementFromPoint(x,y);
      let parents=[];
      for(let p=e;p;p=p.parentElement) {
        const a=p.getBoundingClientRect(),s=getComputedStyle(p);
        parents.push({el:p.id||p.className||p.tagName,y:a.y,end:a.bottom,w:a.width,h:a.height,st:p.scrollTop,ch:p.clientHeight,sh:p.scrollHeight,oy:s.overflowY,behavior:s.scrollBehavior,transform:s.transform,anim:p.getAnimations().map(t=>[t.transitionProperty||t.animationName,t.playState])});
      }
      return {w:innerWidth,h:innerHeight,x,y,hit:!!h&&(h===e||e.contains(h)),top:h?.id||h?.tagName||null,disabled:e.disabled,parents};
    })()`);
    const {parents,...short}=sample;
    console.log('FIT '+JSON.stringify({trial,phase,...short}));
    fs.appendFileSync(path.join(RUN_DIR,'fit.jsonl'),JSON.stringify({trial,phase,...sample})+'\n');
    return sample;
  };
  for(let trial=0;trial<8;trial++){
    await viewport(1400,900);
    await readFit(trial,'wide','settled');
    await viewport(1280,720);
    const a=await readFit(trial,'initial','nearest');
    const b=await readFit(trial,'twoFrames','settled');
    const c=await readFit(trial,'realign','nearest');
    const d=await readFit(trial,'rest','settled');
    if(!a.hit||!d.hit||trial===0)await shot('fit-'+trial+'-nearest');
    if(!d.hit) {
      await readFit(trial,'center','center');
      await shot('fit-'+trial+'-center');
    }
  }
  await viewport(1400,900);
  await readFit(-1,'beforeOriginal','settled');
  await viewport(1280,720);
  await readFit(-1,'afterResize','settled');
  await click('#smFit');
