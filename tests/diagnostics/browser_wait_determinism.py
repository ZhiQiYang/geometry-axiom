#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
problems = []


def require(text, needle, marker):
    if needle not in text:
        problems.append(f"{marker}: missing {needle!r}")


space = (ROOT / "geometry-web/space_model_test.js").read_text(encoding="utf-8")
assembly = (ROOT / "geometry-web/assembly_bay_repeat_test.js").read_text(encoding="utf-8")
parameter = (ROOT / "geometry-web/parameter_workflow_test.js").read_text(encoding="utf-8")
profile = (ROOT / "geometry-web/profile_space_test.js").read_text(encoding="utf-8")
cdp = (ROOT / "geometry-web/cdp_test.js").read_text(encoding="utf-8")

review_click = "await click('#smReviewJump');"
review_wait = "await wait(`document.querySelector('#smReviewFaces').open && document.querySelector('#smGeneratedFaces').getBoundingClientRect().height>0`,'GEO210 review disclosure and generated face list');"
review_check = "check('GEO210 review disclosure opens the actual generated face list'"
require(space, review_wait, "WAIT_GEO210_DISCLOSURE")
if review_wait in space and not (space.index(review_click) < space.index(review_wait) < space.index(review_check)):
    problems.append("WAIT_GEO210_DISCLOSURE: explicit wait must stay between click and assertion")
for needle in ("referenceBusy:", "objectBusy:", "r12ColdStage:", "r12IdleStage:"):
    require(space, needle, "WAIT_R12_TIMEOUT_DETAIL")

require(assembly, "const bindingReady=id=>", "WAIT_R06_BINDING_READY")
require(assembly, "const openBinding=async", "WAIT_R06_BINDING_READY")
binding_start = assembly.find("const bindingReady=id=>")
binding_end = assembly.find("const openBinding=async", binding_start)
if binding_start >= 0 and binding_end > binding_start:
    require(assembly[binding_start:binding_end], "document.elementFromPoint", "WAIT_R06_BINDING_HIT")
require(assembly, "expression=>cold.read(expression)", "WAIT_R06_COLD_READER")
for forbidden in (
    "await ctl('#btnNewAssembly');await ctl('[data-asm-binding=\"1\"]')",
    "await ctl('#btnNewAssembly');await ctl('[data-asm-binding=\"2\"]')",
    "await cold.ctl('#btnNewAssembly');await cold.wait(`!!document.querySelector('[data-asm-binding=\"1\"]')`)",
):
    if forbidden in assembly:
        problems.append(f"WAIT_R06_BINDING_READY: fixed-attempt entry remains: {forbidden}")

require(parameter, "window.__manualPreviewTimer={scheduled:0,cleared:0,ids:new Set(),next:0}", "WAIT_P76_TIMER_CANCEL")
require(parameter, "window.__manualPreviewReleases.length===1&&window.__manualPreviewCalls===1&&window.__manualPreviewTimer.scheduled>0&&window.__manualPreviewTimer.cleared===window.__manualPreviewTimer.scheduled&&window.__manualPreviewTimer.ids.size===0", "WAIT_P76_ADAPTER_ENTRY")
manual_start = parameter.find("window.__manualPreviewOriginal=EngineeringAdapter.preview")
manual_end = parameter.find("check('修改原卡不影響匯入副本'", manual_start)
manual_segment = parameter[manual_start:manual_end]
if "await sleep(650)" in manual_segment:
    problems.append("WAIT_P76_ADAPTER_ENTRY: fixed 650 ms sleep remains")

require(profile, "window.__r12IdleStage=state", "WAIT_R12_IDLE_DETAIL")
require(profile, "window.__r12ColdStage=state", "WAIT_R12_COLD_DETAIL")

require(cdp, "const waitPlaceHeader = value => waitForUI(", "WAIT_P37_VISIBLE_COMPLETION")
require(cdp, "window.__p37BoundaryGate.waiting===true`,2500", "WAIT_P37_BOUNDARY_GATE")
require(cdp, "innerWidth===${width}&&!document.body.classList.contains('drawer-left-open')&&!document.body.classList.contains('drawer-right-open')`,200", "WAIT_P37_VIEWPORT")
for forbidden in (
    "for(let i=0;i<100;i++) { if(await eval_(`$('workspacePlaceTag').textContent.includes",
    "for(let i=0;i<100;i++) {\n      pendingBoundary=await eval_(`window.__p37BoundaryGate.waiting`)",
    "await eval_(`closePanels();closeMenus()`);await sleep(200)",
):
    if forbidden in cdp:
        problems.append(f"WAIT_P37_FIXED_POLL: fixed wait remains: {forbidden}")

require(cdp, "await waitForUI(`!oc.focus&&!oc.edit`,200);", "WAIT_P65_ENTRY")
require(cdp, "await waitForUI(`$('smWorkspace').open&&!!$('smTryRectangle')", "WAIT_P65_CONTROLS")
require(cdp, "await waitForUI(`!$('smWorkspace').open`,100);", "WAIT_P65_CLOSE")
for forbidden in (
    "await eval_(`leaveFocus();setView3(false)`);await sleep(200)",
    "await clickControl('#btnSpaceModelTrial');await sleep(200)",
    "for (const type of ['keyDown','keyUp']) await send('Input.dispatchKeyEvent',{type,key:'Escape',code:'Escape',windowsVirtualKeyCode:27});\n    await sleep(100);",
):
    if forbidden in cdp:
        problems.append(f"WAIT_P65_FIXED_DELAY: fixed wait remains: {forbidden}")

if problems:
    raise SystemExit("\n".join(problems))
print("WAIT_GEO210_DISCLOSURE PASS")
print("WAIT_R06_BINDING_READY PASS")
print("WAIT_P76_ADAPTER_ENTRY PASS")
print("WAIT_R12_TIMEOUT_DETAIL PASS")
print("WAIT_P37_VISIBLE_COMPLETION PASS")
print("WAIT_P65_CONTROLS PASS")
