# 由 App 另存的 .gcanvas 造兩個錯包：只改 manifest.json 裡 framing-template-recipes 的 v2 配方 template；其餘 member 原 bytes。
import sys, json, zipfile
src, wrong, unknown = sys.argv[1:4]
z = zipfile.ZipFile(src)
members = [(i, z.read(i.filename)) for i in z.infolist()]
def write(dst, fn):
    with zipfile.ZipFile(dst, 'w', zipfile.ZIP_STORED) as out:
        for info, data in members:
            if info.filename == 'manifest.json':
                m = json.loads(data); rec = [r for r in m['featureAttachments']['records'] if r['kind'] == 'framing-template-recipes'][0]
                r = [r for r in rec['value']['recipes'] if r['template']['version'] == 2][0]; fn(r['template'])
                data = json.dumps(m, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
            out.writestr(info.filename, data)
def bad_pin(t): t['policyFingerprint'] = '0' * 64
def unk(t): t['version'] = 999; t['policyFingerprint'] = 'f' * 64
write(wrong, bad_pin); write(unknown, unk)
print('ok')
