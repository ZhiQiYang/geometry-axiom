"""由作者輸入推導拒絕條件；不從產品的拒絕結果反推 oracle。"""
from .driver import require


# 已知且直接相關的違規集合；single-clause 不等於單一實作 guard。
DESCRIPTIONS = (
    ('frame-parallel', ['I1', 'D2'], 'single-clause', 'U=+x,V=-x；內積非零且叉積為零'),
    ('outline-crossing', ['I2'], 'single-clause', 'x=40 垂直邊穿越第一條 y=0 邊'),
    ('hole-outside', ['I2'], 'single-clause', '孔 x=500 超過外環 max x=400'),
    ('short-fixity', ['I3'], 'single-clause', '四邊但明示三個 fixity'),
    ('outside-timber-width', ['I5', 'R6'], 'compound-guard', 'value<=9 而 A>=20，正側半寬超過宿主'),
    ('free-end-u', ['I6', 'R6(d)'], 'compound-guard', '已知 boundary 92 終端 e1 改為 FREE'),
    ('free-end-v', ['I6', 'R6(d)'], 'compound-guard', '改沿 +v，終端接到原本 FREE 的 e2'),
    ('missing-guide-host', ['I7', 'I9', 'D6a'], 'compound-guard', 'placement 77 不存在，且裸數不是合法來源式'),
    ('delete-used-boundary', ['I8', 'I9'], 'dependency-delete', 'boundary 1 有 placement/grid/timber 依賴，不是前向引用探針'),
    ('reversed-parent-lines', ['I10', 'I25'], 'compound-guard', '兩條父線反序；既有子格亦可能失去合法 cell'),
    ('parent-line-outside', ['I10', 'I25'], 'compound-guard', '第一父線小於宿主 min x；同時影響既有子格'),
    ('second-main-grid', ['I10'], 'single-clause', 'host 1 已有 main grid 1，新增不同 id 的 main grid'),
    ('parallel-overlap', ['I11', 'R6'], 'compound-guard', '平行主支間距小於截面半寬和；strip 與 pair guard 可重疊阻擋'),
    ('retired-free-uv', ['I12'], 'syntax-refusal', 'at 自由 uv 語法已廢除'),
    ('missing-canvas-target', ['I14'], 'single-clause', 'boundary 77 不存在'),
    ('unknown-role', ['I18'], 'syntax-refusal', 'role invalid 不在白名單'),
    ('custom-without-priority', ['I18'], 'syntax-refusal', 'custom 明確缺 priority，不得補預設'),
    ('primary-with-priority', ['I18'], 'syntax-refusal', 'priority 只能配 custom'),
    ('parallel-secondary', ['I21'], 'single-clause', 'timber 2 保持 +v primary；timber 1 同軸改 secondary'),
    ('too-many-subdivisions', ['I25', 'I10'], 'compound-guard', 'n=66 超過65且產生65內線；跨度亦可能除不盡'),
    ('outside-d1', ['D1'], 'numeric-domain', '100000001 超出D1，不是合法輸入超執行器容量的I33'),
)


def describe(lines):
    require(len(lines) == len(DESCRIPTIONS), 'Z5_SETUP_PROBE_INVENTORY', len(lines))
    return [dict(probe_id=name, clause=clause, line=line,
                 expected_violations=violations, classification=kind,
                 input_oracle=oracle, independent_guard_kill=False)
            for (clause, line), (name, violations, kind, oracle) in zip(lines, DESCRIPTIONS)]


def observed_violations(reply):
    """保存每個巢狀 violation 及路徑；原 reply 另存，不猜 guard 可達性。"""
    found = []
    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key == 'violations' and isinstance(child, list):
                    found.extend({'path': path + [key, i], 'value': item}
                                 for i, item in enumerate(child))
                else:
                    walk(child, path + [key])
        elif isinstance(value, list):
            for i, child in enumerate(value):
                walk(child, path + [i])
    walk(reply, [])
    return found
