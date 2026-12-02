"""接上新的裁切入口，其餘 PDF 到真實採購 CSV 的原驗收逐句保留。"""
from pathlib import Path
import sys

source, target = map(Path, sys.argv[1:3])
original = source.read_text(encoding="utf-8")
start = original.index("async function openScheduleCutting() {")
end = original.index("\n}", start) + len("\n}")
text = original[:start] + """async function openScheduleCutting() {
  const entry = '#timberScheduleCutting';
  const hit = await L.reveal(S, entry);
  if (!hit) throw Error('S8_CUTTING_BUTTON_REQUIRED');
  await L.clickAt(S, hit.x, hit.y);
  const open = await waitFor(S, "document.querySelector('#cuttingDialog')?.open === true", 15000);
  return open && await L.visible(S, '#cuttingDialog');
}""" + original[end:]
text = text.replace("L.visible(S, '#timberScheduleOrder')", "L.visible(S, '#timberScheduleCutting')")
before = "const r = await L.rect(S, '#cuttingExport');"
assert text.count(before) == 1
text = text.replace(before, """const r = await L.reveal(S, '#cuttingExport');
      if (!r) throw Error('S8_PURCHASE_EXPORT_CONTROL_REQUIRED');""")
assert text.count("S8_PURCHASE_SIX_AND_CSV_CONSERVES_EACH_STOCK") == 1
target.write_text(text, encoding="utf-8")
