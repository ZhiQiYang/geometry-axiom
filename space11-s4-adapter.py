import hashlib
import os
from pathlib import Path

out = Path(os.environ["OUT"])
source = (out / "h4-original-walk.js").read_text(encoding="utf-8")
prefix, suffix = source.split("  await step('S5_FINISH_AND_FILL',")
assert prefix.count("  await step(") == 4
assert "'S4_SPACE_COPY_HAS_INDEPENDENT_WORLD_ID'" in prefix

def once(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)

# The pointer listener records whether the user action reached the intended control.
helper = """
async function clickCeilingControl(selector, label) {
  const loc = S.p.locator(selector);
  await loc.scrollIntoViewIfNeeded();
  const first = await loc.evaluate(el => {
    const rect = el.getBoundingClientRect();
    const front = document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2);
    return {label:el.textContent,disabled:el.disabled===true,center:[rect.x+rect.width/2,rect.y+rect.height/2],
      centerHits:el.contains(front),front:front?.outerHTML?.slice(0,180)};
  });
  const record={selector,label,first};
  (R.pointerProof ||= []).push(record);
  await shot("4-"+label+"-before");
  if(first.disabled)throw Error("H4_S4_DISABLED_"+label);
  await S.p.evaluate(selector => {
    const el=document.querySelector(selector);
    window.h4S4LastTrusted=null;
    document.addEventListener("click",event=>{
      window.h4S4LastTrusted={trusted:event.isTrusted,own:event.composedPath().includes(el),x:event.clientX,y:event.clientY};
    },{capture:true,once:true});
  },selector);
  await loc.click({timeout:10000});
  record.click=await S.p.evaluate(()=>window.h4S4LastTrusted);
  if(!record.click?.trusted||!record.click.own)throw Error("H4_S4_TRUSTED_TARGET_"+label);
  await L.sleep(300);
}
"""
adapted = once(prefix, "  await L.newProject(S); await L.lesson(S);",
               "  await L.lesson(S); await L.newProject(S); await L.lesson(S);")
adapted = once(adapted, "const pfStatus =", helper + "\nconst pfStatus =")
for original, replacement in [
    ("await L.click(S,'#smTabSetup',{wait:300})", "await clickCeilingControl('#smTabSetup','setup')"),
    ("await L.click(S,'#smReviewFaces > summary',{wait:300})", "await clickCeilingControl('#smReviewFaces > summary','review')"),
    ("await L.click(S,topSelector,{wait:300});", "await clickCeilingControl(topSelector,'saved-top');"),
    ("await L.click(S,'[data-sm-finish-copy]',{wait:500});", "await clickCeilingControl('[data-sm-finish-copy]','copy');")
]:
    adapted = once(adapted, original, replacement)
assert [line for line in prefix.splitlines() if "ok(" in line] == [
    line for line in adapted.splitlines() if "ok(" in line]
path = Path(os.environ["S4_WALK"])
path.write_bytes((adapted+"  R.errors=S.errs; await S.b.close(); return;\n  await step('S5_FINISH_AND_FILL',"+suffix).encode())
print("H4 S1-S4 source prefix",hashlib.sha256(prefix.encode()).hexdigest(),"executed",hashlib.sha256(path.read_bytes()).hexdigest())
