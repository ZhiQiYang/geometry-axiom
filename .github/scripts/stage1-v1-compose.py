from pathlib import Path
import re
import subprocess
import sys

bridge = Path(sys.argv[2]) / 'geometry-web/framing_template_bridge.inc'
data = bridge.read_bytes()

if sys.argv[1] == 'merge':
    conflicts = re.compile(rb'^<<<<<<< HEAD\r?\n(.*?)^=======\r?\n(.*?)^>>>>>>> 2676756a2223923df033a6cb94c059e71ae6f114\r?\n', re.M | re.S)
    seen = []
    def resolve(match):
        ours, main = match.groups()
        eol = b'\r\n' if b'\r\n' in ours else b'\n'
        if b'WORLD_MAX_GUIDES' in ours and b'if(!c->profile->beam&&' in main:
            assert not seen
            seen.append('flat-capacity')
            return b'    if(!c->profile->beam){' + eol + b''.join(b'    '+row for row in ours.splitlines(keepends=True)) + b'    }' + eol
        assert seen == ['flat-capacity']
        assert b'if(valid&&c->version==2)' in ours
        assert b'if(valid&&c->profile->candidate_fingerprint)' in main
        assert b'if(!valid&&c->profile->beam)' in main
        seen.append('failure-response')
        rows = ours.splitlines(keepends=True)
        assert sum(b'else eng_bridge_error' in row for row in rows) == 1
        rows[0] = main.splitlines(keepends=True)[0]
        rows = [row.replace(b'if(!strcmp(c->failure_code,"CAPACITY"))',
                            b'if(!c->profile->beam&&!strcmp(c->failure_code,"CAPACITY"))')
                   .replace(b'else eng_bridge_error(c->failure_code,message);',
                            b'else eng_bridge_error(c->profile->beam?c->failure_code:"NATIVE_INVALID",message);')
                for row in rows]
        return b''.join(rows)
    normalized = conflicts.sub(resolve, data)
    assert seen == ['flat-capacity', 'failure-response']
    assert b'<<<<<<<' not in normalized and b'>>>>>>>' not in normalized
else:
    original = subprocess.check_output(['git','show','539133eb2845034f3e16d629e5c165eeccdfabe4:geometry-web/framing_template_bridge.inc'],cwd=bridge.parents[1])
    nl = b'\r\n' if b'\r\n' in data else b'\n'
    original = original.replace(b'\r\n', b'\n').replace(b'\n', nl)
    start = b'/* H stages the generator'
    evaluate = b'static bool framing_template_evaluate('
    marks = original[original.index(start):original.index(evaluate)]
    assert marks.count(b'    if(!c->plan.mark_count||') == 1
    marks = marks.replace(b'    if(!c->plan.mark_count||', b'    if(c->profile->beam||!c->plan.mark_count||')
    loop_start = b'    for(size_t k=0;k<c->plan.mark_count&&ok;++k){' + nl
    members = b'    for(size_t k=0;k<c->plan.count&&ok;++k){' + nl
    call = b'    if(!(ok=framing_template_marks(w,c)))goto done;' + nl
    assert data.count(evaluate) == 1
    left, right = data.split(evaluate)
    assert right.count(loop_start) == 1 and right.count(members) == 1
    a, b = right.index(loop_start), right.index(members)
    old_loop = right[a:b]
    assert b'geo_guides_values' in old_loop and b'framing_template_line(w,text)' in old_loop
    normalized = left + marks + evaluate + right[:a] + call + right[b:]

bridge.write_bytes(normalized)
