'use strict';
// 記錄 Chromium 的可信操作及本機產品的相關請求。兩者皆不干預路由或回覆。
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.V1_PLAYWRIGHT_MODULE);
const output = path.join(process.env.V1_OUT, 'trusted-wire.ndjson');
const append = value => fs.appendFileSync(output, JSON.stringify(value) + '\n');
const launch = chromium.launch.bind(chromium);
chromium.launch = async (...args) => {
  const browser = await launch(...args);
  const newPage = browser.newPage.bind(browser);
  browser.newPage = async (...args) => {
    const page = await newPage(...args);
    const pending = new Set();
    await page.exposeBinding('__h1TrustedObservation', ({frame}, value) => {
      if(frame===page.mainFrame()) append({type:'input',...value});
    });
    await page.addInitScript(() => {
      document.addEventListener('click', e => {
        const e1=e.target.closest('[data-ft-action],[data-ft-field],[data-face-settings],[data-fi-tab],[data-panel-fill-open],[data-kind][data-id],[data-face-product-mode],button');
        if(!e1 || !e.isTrusted) return;
        window.__h1TrustedObservation({width:innerWidth, trusted:e.isTrusted, timestamp:e.timeStamp,
          id:e1.id, text:(e1.innerText||'').trim().slice(0,90),dataset:{...e1.dataset}});
      },{capture:true});
    });
    page.on('response',response=>{
      const req=response.request(),url=new URL(response.url());
      if(url.origin!==new URL(process.env.V1_URL).origin||req.method()!=='POST')return;
      const data=req.postDataJSON();
      if(!url.pathname.startsWith('/framing-template/') &&
         !(url.pathname==='/api' && (data?.cmd||'').startsWith('framing-template-')))return;
      const p=response.json().then(reply=>append({type:'network',url:url.pathname,request:data,reply}))
        .catch(error=>append({type:'observation-error',error:String(error)}));
      pending.add(p);p.finally(()=>pending.delete(p));
    });
    const close=browser.close.bind(browser);
    browser.close=async (...opts)=>{await Promise.all(pending);return close(...opts);};
    return page;
  };
  return browser;
};
