"""P78 transport recovery: real Chromium, isolated trial component.

Run: python tests/diagnostics/p78_retry_regression.py --browser /path/to/chromium
The query and recovery outcomes are controlled fixtures, not the native bridge.
No test-runner registration or historical golden count is changed here.
"""
import argparse
from pathlib import Path
from playwright.sync_api import TimeoutError as PlaywrightTimeout, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
# Execute the exact app capture guard in the isolated browser; the rest of app.js
# requires the actual application/bridge and is outside this component fixture.
APP = (ROOT / 'geometry-web/app.js').read_text(encoding='utf-8')
START = APP.index('/* 文件層快捷鍵仍停止；選單鍵、選單內鍵盤操作與重試按鈕有精確豁免。 */')
END = APP.index('async function apiRequest(cmd, roomLease = null)', START)
KEY_GUARD = APP[START:END]
HTML = '''<!doctype html><meta charset="utf-8"><button id="connectionRetry">outside retry</button>
<dialog id="infiniteGridWorkspace"><div id="host"></div><svg id="view"></svg></dialog>'''
SETUP = '''() => {
  window.connection={phase:'ready'};window.$=id=>document.getElementById(id);window.connectionCanvasView=()=>false;
  window.GeometryApplication={woodworking:{section:{A:27,B:33},trialFaces:[{value:27,thickness:33}]}};
  const dialog=document.getElementById('infiniteGridWorkspace'),view=document.getElementById('view');
  const svg=(tag,attrs,host)=>{const n=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);host.append(n);return n;};
  const fixture=window.fixture={calls:[],recoveries:0,alive:true,reply:'transport',recoverReady:true,hold:false,release:null};
  const exact={ok:true,exact:true,mode:'exact',axes:{u:{lines:[]},v:{lines:[{index:'0',segments:[{a:[0,400],b:[2400,400]}]}]}}};
  const redraw=()=>{if(!fixture.alive)return;view.replaceChildren();trial.render({svg,label:(p,x,y,t,a)=>{svg('text',{x,y,...a},p).textContent=t;},plot:view,px:x=>x,py:y=>y,scale:1},'grid-system 0 name-hex 41 main-along none u repeat 0 600 v repeat 0 400','', 'fixture-source');};
  const trial=GridTrial.mount(document.getElementById('host'),{
    view,current:()=>fixture.alive&&dialog.open,redraw,point:()=>[0,0],inPlot:()=>true,fit:()=>{},
    query:async cmd=>{fixture.calls.push(cmd);if(connection.phase!=='ready')return {ok:false,transport:true,error:'fixture gate: 無法連上服務'};if(fixture.reply==='transport'){connection.phase='error';return {ok:false,transport:true,error:'fixture abort'};}if(fixture.reply==='capacity')return {ok:false,code:'QUERY_CAPACITY'};return exact;},
    recover:async()=>{fixture.recoveries++;if(fixture.hold)await new Promise(r=>fixture.release=r);if(fixture.recoverReady)connection.phase='ready';return fixture.recoverReady;}
  });
  fixture.redraw=redraw;fixture.dispose=()=>{fixture.alive=false;trial.dispose();dialog.close();};
  dialog.showModal();document.getElementById('igTrial').open=true;
}'''


def require(value, name, detail=None):
    if not value:
        raise AssertionError(f'{name}: {detail}')


def state(page, wanted):
    page.wait_for_function("wanted => document.getElementById('igTrial').dataset.trialState === wanted", arg=wanted, timeout=5000)


def setup(page, reply='transport'):
    page.goto("about:blank")
    page.set_content(HTML)
    page.add_script_tag(path=str(ROOT / 'geometry-web/grid-trial.js'))
    page.evaluate(SETUP)
    page.add_script_tag(content=KEY_GUARD)
    page.evaluate('(reply)=>fixture.reply=reply', reply)
    page.locator('#igTrialEnabled').check()
    state(page, 'error')


def exercise(page, keyboard):
    setup(page)
    retry=page.locator('#igTrialRetry')
    require(retry.count()==1 and retry.is_visible() and retry.is_enabled(), 'P78_RETRY_REACHABLE', 'failed current trial has no accessible retry inside modal')
    require(page.locator('[data-ig-trial-ghost]').count()==0, 'P78_NO_FAILED_GHOST')
    baseline=page.evaluate('fixture.calls.slice()')
    require(len(baseline)==1, 'P78_NO_AUTO_RETRY', baseline)
    page.evaluate('fixture.reply="exact";fixture.hold=true')
    if keyboard:
        require(page.evaluate('document.activeElement.id==="igTrialRetry"'), 'P78_KEYBOARD_FOCUS')
        page.keyboard.press('Enter')
    else:
        retry.click()
    page.wait_for_function('fixture.release !== null', timeout=5000)
    require(page.evaluate('fixture.calls.length===1 && fixture.recoveries===1'), 'P78_WAIT_FOR_RECOVERY')
    page.evaluate("document.getElementById('igTrialRetry').click()")
    require(page.evaluate('fixture.recoveries===1'), 'P78_NO_DUPLICATE_RECOVERY')
    page.evaluate('fixture.release()')
    page.wait_for_function("!document.getElementById('igTrialRetry').disabled", timeout=5000)
    require(page.evaluate("['pending','ready'].includes(document.getElementById('igTrial').dataset.trialState)"), 'P78_CURRENT_REQUERY_SCHEDULED')
    state(page, 'ready')
    require(page.evaluate('fixture.calls.length===2 && fixture.calls[0]===fixture.calls[1]'), 'P78_SAME_QUERY', page.evaluate('fixture.calls'))
    require(page.locator('#igTrialWidth').input_value()=='2400' and page.locator('#igTrialHeight').input_value()=='1800', 'P78_KEEP_DIMENSIONS')
    require(page.locator('[data-ig-trial-ghost]').count()==1 and not retry.is_visible(), 'P78_EXACT_RESULT')
    setup(page, 'capacity')
    require(not retry.is_visible(), 'P78_NO_RETRY_FOR_CAPACITY')
    setup(page)
    page.evaluate('fixture.recoverReady=false')
    retry.click()
    page.wait_for_function("fixture.recoveries===1 && !document.getElementById('igTrialRetry').disabled", timeout=5000)
    require(page.evaluate('fixture.calls.length===1') and retry.is_visible(), 'P78_RECOVERY_FAILURE_NO_QUERY')
    page.evaluate('fixture.recoverReady=true;fixture.hold=true;fixture.reply="exact"')
    retry.click()
    page.wait_for_function('fixture.release !== null', timeout=5000)
    page.locator('#igTrialEnabled').uncheck()
    page.evaluate('fixture.release()')
    page.wait_for_timeout(300)  # exceed original 180ms debounce; prove no query
    require(page.evaluate('fixture.calls.length===1') and not retry.is_visible(), 'P78_DISABLED_GENERATION_NOT_REPLAYED')
    setup(page)
    page.evaluate('fixture.hold=true;fixture.reply="exact"')
    retry.click()
    page.wait_for_function('fixture.release !== null', timeout=5000)
    page.evaluate('fixture.dispose();fixture.release()')
    page.wait_for_timeout(300)
    require(page.evaluate('fixture.calls.length===1'), 'P78_DISPOSED_GENERATION_NOT_REPLAYED')
    # Input edited while recovery is held: that new trial hits the offline gate.
    # Once recovery is ready, the current input must be queried without another press.
    setup(page)
    page.evaluate('fixture.hold=true;fixture.reply="exact"')
    retry.click()
    page.wait_for_function('fixture.release !== null', timeout=5000)
    page.locator('#igTrialWidth').fill('1200')
    page.wait_for_function('fixture.calls.length===2', timeout=5000)
    state(page, 'error')
    page.evaluate('fixture.release()')
    try:
        page.wait_for_function("document.getElementById('igTrial').dataset.trialState==='ready'", timeout=3000)
    except PlaywrightTimeout:
        pass  # judged by the named assertion below
    calls=page.evaluate('fixture.calls.slice()')
    note=page.locator('#igTrialNote').text_content()
    require(len(calls)==3 and calls[2]==calls[1] and calls[2]!=calls[0] and page.evaluate('fixture.recoveries===1')
            and not retry.is_visible() and '無法連上' not in note and page.locator('#igTrialWidth').input_value()=='1200',
            'P78_CHANGED_INPUT_REQUERIED_AFTER_RECOVERY', {'calls':calls,'note':note,'state':page.evaluate("document.getElementById('igTrial').dataset.trialState")})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', required=True)
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.browser, headless=True, args=['--no-sandbox'])
        try:
            for width,height in [(1400,1000),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height})
                page.set_default_timeout(5000)
                exercise(page, keyboard=width==1400)
                page.close()
                print(f'P78_RETRY_REGRESSION {width}x{height}: PASS')
        finally:
            browser.close()


if __name__=='__main__':
    main()
