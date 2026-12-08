"""有相鄰合法對照的輸入探針；只經公開命令建立 World。"""
from .driver import require
from .rejections import _load, _reject, _same


def free_edge_witness(bridge, directory, branch):
    """Each branch starts legal, then changes exactly one used stop to FREE."""
    if branch not in ("u-end", "u-start", "v-end", "between"):
        raise ValueError("unknown FREE witness")
    if branch == "between":
        timber = ('timber 92 20 30 role boundary\n'
                  'place 92 on 3 at-face e0 between e3 e1 +u +n\n')
    else:
        at = 'e3 +v' if branch == 'v-end' else 'e0 +u'
        timber = 'timber 92 20 30 role boundary\nplace 92 on 3 at-face ' + at + ' +n\n'
    text = ('surface 3 origin 0 0 0 u +x v +y outline 0,0 400,0 400,400 0,400\n' + timber)
    require(bridge.command('reset').get('ok'), 'Z5_SETUP_FREE_RESET', branch)
    reply = _load(bridge, directory / ('free-' + branch + '.scene'), text)
    require(reply.get('ok'), 'Z5_SETUP_FREE_LEGAL_NEIGHBOUR', reply)
    fixities = {'u-end': 'F X F F', 'u-start': 'F F F X',
                'v-end': 'F F X F', 'between': 'F X F F'}
    command = 'line boundary 3 outline 0,0 400,0 400,400 0,400 fixity ' + fixities[branch]
    result = _reject(bridge, command, 'I6')
    return {'branch': branch, 'legal_neighbour': text, 'command': command, 'reply': result}


def geometry_witness(bridge, directory, clause):
    hole = ' hole 400,400 600,400 600,600 400,600' if clause == 'I5' else ''
    text = ('surface 1 origin 0 0 0 u +x v +y outline 0,0 1000,0 1000,1000 0,1000' + hole + '\n'
            'spec xpos 200\nguide 1 1 v spec:xpos\n'
            'timber 90 20 30 role boundary\nplace 90 on 1 at-face e0 +u +n\n'
            'timber 91 20 30 role boundary\nplace 91 on 1 at-face e2 +u +n\n'
            'timber 1 20 30 role primary\nplace 1 on 1 at-line guide 1 between t90 t91 +v +n\n')
    if clause == 'I11':
        text += ('spec other 600\nguide 2 1 v spec:other\n'
                 'timber 2 20 30 role primary\nplace 2 on 1 at-line guide 2 between t90 t91 +v +n\n')
    require(bridge.command('reset').get('ok'), 'Z5_SETUP_WITNESS_RESET', clause)
    reply = _load(bridge, directory / (clause + '.scene'), text)
    require(reply.get('ok'), 'Z5_SETUP_WITNESS_LEGAL_NEIGHBOUR', reply)
    # I5：帶寬20的 x=500 主支跨孔；I11：中心200/210、各寬20，正面積相交。
    command = 'line spec xpos 500' if clause == 'I5' else 'line spec other 210'
    reply = _reject(bridge, command, clause)
    return {'clause': clause, 'command': command, 'legal_neighbour': text,
            'reply': reply, 'independent_guard_kill': False}


def isolated_inputs(bridge, directory):
    """先驗合法鄰例再試唯一擾動；不由拒絕結果篩選輸入。"""
    text = ('surface 1 origin 0 0 0 u +x v +y outline 0,0 400,0 400,400 0,400\n'
            'spec offset 200\nguide 1 1 v spec:offset\n'
            'spec outside 500\nguide 2 1 u spec:outside\n'
            'grid 1 on 1 main-along v u 80 240 v 80 240\n'
            'grid-system 0 name-hex 5a35 main-along none u repeat 0 1 v none\n')
    require(bridge.command('reset').get('ok'), 'Z5_SETUP_ISOLATED_RESET', '')
    loaded = _load(bridge, directory / 'isolated.scene', text)
    require(loaded.get('ok'), 'Z5_SETUP_ISOLATED_LEGAL_NEIGHBOUR', loaded)
    outside = next(g for g in bridge.command('references')['guides'] if g['id'] == 2)
    require(outside['segments'] == [], 'Z5_I7_EMPTY_VISIBLE_SEGMENTS_ARE_LEGAL', outside)
    probes = (
        ('I7', 'line guide 3 1 v spec:missing', 'missing-spec'),
        ('I7', 'line guide 1 1 v guide:1', 'self-cycle'),
        ('I10', 'line grid 1 on 1 main-along v u 240 80', 'no-child-reversed-lines'),
        ('I10', 'line grid 1 on 1 main-along v u -1 240', 'no-child-outside-lines'),
        ('I18', 'line timber 99 20 30', 'role-absent'),
        ('I25', 'line subgrid 2 parent 1 cell u line:0 line:1 v line:0 line:1 divisions u 3 v 2', '160-not-divisible-by-3'),
    )
    rows = []
    for clause, command, name in probes:
        rows.append({'probe_id': name, 'clause': clause,
                     'reply': _reject(bridge, command, clause), 'independent_guard_kill': False})
    timber = 'timber 90 20 30 role boundary\n'
    place = 'place 90 on 1 at-face e0 +u +n\n'
    legal = text + timber + place
    require(_load(bridge, directory / 'i9-legal.scene', legal).get('ok'),
            'Z5_SETUP_I9_LEGAL_NEIGHBOUR', legal)
    for name, invalid in (('unplaced-eof', text + timber), ('forward-host', timber + place + text)):
        path = directory / (name + '.scene')
        path.write_bytes(invalid.encode())
        rows.append({'probe_id': name, 'clause': 'I9',
                     'reply': _reject(bridge, 'loadfile ' + str(path), 'I9'),
                     'independent_guard_kill': False})
    # [0,64] 包含65條合法無限格線；64是本次查詢宣告上限。
    before = bridge.snapshot()
    enough = bridge.command('grid-query system 0 rect 0 0 63 1 mode exact limit 64')
    require(enough.get('ok') is True, 'Z5_SETUP_I33_ADJACENT_QUERY', enough)
    _same(bridge, before, 'I33:legal-query')
    over = _reject(bridge, 'grid-query system 0 rect 0 0 64 1 mode exact limit 64', 'I33')
    require(over.get('code') == 'QUERY_CAPACITY' and not over.get('axes'), 'Z5_I33', over)
    rows.append({'probe_id': 'exact-query-65-over-64', 'clause': 'I33', 'reply': over,
                 'independent_guard_kill': False})
    return rows
