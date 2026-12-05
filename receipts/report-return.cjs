  const note=page.locator('[data-pf-space-source]');
  const displayed=await note.count()===1&&await note.isVisible();
  const anchor=displayed?note:page.locator('#pfTitle');
  await anchor.scrollIntoViewIfNeeded();
  const box=await anchor.boundingBox(),view=page.viewportSize();
  const onScreen=!!box&&box.width>0&&box.height>0&&box.x<view.width&&box.x+box.width>0&&box.y<view.height&&box.y+box.height>0;
  const responses=calls.map(({request,...row})=>row);
  const lastRead=responses.map(x=>x.cmd).lastIndexOf('panel-fill-read');
  const lastNative=responses.slice(lastRead+1).filter(x=>x.cmd==='surfaces');
  const secondFrame=lastNative.at(-1)?.copy?.[0];
  const reread=lastRead>=0&&lastNative.length>=1&&lastNative.at(-1).ok===true&&
    lastNative.at(-1).status===200&&lastNative.at(-1).copy.length===1&&
    ['id','boundary','origin','u','v','normal'].every(k=>JSON.stringify(secondFrame[k])===JSON.stringify(native[k]));
  check('SPACE11_UI_RETURN_REAUTHENTICATES_AND_PRESERVES_COPY_SOURCE',displayed&&onScreen&&
    before.note===after.note&&after.note?.includes('框架已核對')&&reread,
    {noteBefore:before.note,noteAfter:after.note??null,displayed,onScreen,box,responses,lastRead,secondFrame});
  await snap('11-source-identity-after-material-return');
