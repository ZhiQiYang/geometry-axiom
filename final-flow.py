"""接上新的裁切入口，其餘 PDF 到真實採購 CSV 的原驗收逐句保留。"""
from pathlib import Path
import sys

source, target = map(Path, sys.argv[1:3])
original = source.read_text(encoding="utf-8")
start = original.index("async function openScheduleCutting() {")
end = original.index("\n}", start) + len("\n}")
text = original[:start] + """async function openScheduleCutting() {
  const entry = '#timberScheduleCutting';
  await L.reveal(S, entry);
  const proof = await Pointer.clickWithProof(S, entry);
  if (!proof.pass) throw Error('S8_CUTTING_BUTTON_REQUIRED ' + JSON.stringify(proof));
  const open = await waitFor(S, "document.querySelector('#cuttingDialog')?.open === true", 15000);
  return open && await L.visible(S, '#cuttingDialog');
}""" + original[end:]
text = text.replace("L.visible(S, '#timberScheduleOrder')", "L.visible(S, '#timberScheduleCutting')")
assert "await L.reveal(S, '#cuttingExport')" in text
assert "Pointer.clickWithProof(S, '#cuttingExport')" in text
assert text.count("S8_PURCHASE_SIX_AND_CSV_CONSERVES_EACH_STOCK") == 1
target.write_text(text, encoding="utf-8")
