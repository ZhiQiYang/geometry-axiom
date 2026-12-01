DEFINITION_SOURCE="/* Bind the unchanged definition provider to an application collection. The\n * private kernel provider implementation is available in this unity build\n * (like GeoDocument's value layout above). The adapter only chooses a store;\n * identity, wire encoding, dependencies and result ownership stay in K. */\nstatic const GeoGuideStore *app_definition_guide_bank(const ReferenceEval *ctx, const GeoSourceRef *ref)\n{\n    GeoLinearDefinitionKind kind;\n    uint32_t id;\n    if (!geo_linear_definition_source_decode(ref, &kind, &id) || kind != GEO_LINEAR_DEFINITION_GUIDE)\n        return NULL;\n    const WorldGuideStore *store = &ctx->world->guide_lines;\n    size_t index = app_guides_index(store, id);\n    return index < store->count ? &store->banks[store->slots[index].bank] : NULL;\n}\n\nstatic bool app_definition_describe(void *opaque, const GeoSourceRef *ref, GeoSourceDescriptor *out)\n{\n    ReferenceEval *ctx = opaque;\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    const GeoGuideStore *saved = core->guides;\n    core->guides = app_definition_guide_bank(ctx, ref);\n    bool ok = geo_ld_describe(core, ref, out);\n    core->guides = saved;\n    return ok;\n}\n\nstatic bool app_definition_evaluate(void *opaque, GeoEvalContext *graph, const GeoSourceRef *ref, GeoSourceValue *out)\n{\n    ReferenceEval *ctx = opaque;\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    const GeoGuideStore *saved = core->guides;\n    core->guides = app_definition_guide_bank(ctx, ref);\n    bool ok = geo_ld_evaluate(core, graph, ref, out);\n    core->guides = saved;\n    return ok;\n}\n\nstatic GeoLinearDefinitionSources *app_definition_register(ReferenceEval *ctx)\n{\n    GeoLinearDefinitionSources *core = calloc(1, sizeof *core);\n    if (!core) return NULL;\n    core->graph = ctx->sources;\n    core->datums = &ctx->world->geo.datum_planes;\n    core->token = APP_SOURCE_LINEAR_DEFINITION;\n    GeoSourceProvider provider = {\n        core->token, \"core.linear-definition\", \"geometry.linear-definition/1\",\n        ctx, app_definition_describe, app_definition_evaluate\n    };\n    if (!geo_eval_register(ctx->sources, &provider)) {\n        geo_linear_definition_sources_destroy(core);\n        return NULL;\n    }\n    return core;\n}\n\nstatic bool app_definition_complete(ReferenceEval *ctx)\n{\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    if (!geo_linear_definition_sources_complete(core)) return false; /* K visits all datum definitions. */\n    const WorldGuideStore *store = &ctx->world->guide_lines;\n    for (size_t i = 0; i < store->count; ++i) {\n        GeoSourceValue value;\n        GeoLinearDefinitionKey key;\n        GeoSourceRef ref = geo_linear_definition_source_ref(\n            core->token, GEO_LINEAR_DEFINITION_GUIDE, store->slots[i].id, &key);\n        if (geo_eval_source(ctx->sources, ref, GEO_DEPENDENCY_DEFINITION_REQUIRED, &value) != GEO_SOURCE_OK)\n            return false;\n    }\n    return true;\n}\n\n"
TEST_SOURCE="    def test_V1_product_capacity_keeps_reviewed_kernel_bytes(self):\n        import subprocess\n        from test_geo314_commit_paths import REVIEWED_KERNEL_TREE\n\n        root = Path(__file__).resolve().parents[1]\n        actual = subprocess.check_output(\n            ['git', 'rev-parse', 'HEAD:geometry-core/kernel'], cwd=root, text=True\n        ).strip()\n        self.assertEqual(REVIEWED_KERNEL_TREE, actual, 'V1_REVIEWED_KERNEL_TREE')\n        self.full_guides()\n        before = self.ok('references')['guides']\n        # Delete an early guide and reuse its physical bank slot. The new\n        # guide appears last in authored order, never in the vacant old slot.\n        self.ok('line delete guide 4')\n        self.ok('line guide 129 101 u spec:replacement')\n        after = self.ok('references')['guides']\n        self.assertEqual([row for row in before if row['id'] != 4], after[:-1],\n                         'V1_BANK_FREE_SLOT_PRESERVES_AUTHORED_ORDER')\n        self.assertEqual((129, 200, 'spec:replacement'),\n                         (after[-1]['id'], after[-1]['off'], after[-1]['expression']),\n                         'V1_BANK_REFILL_HAS_NATIVE_CACHE')\n        self.ok('line undo')\n        self.ok('line undo')\n        self.assertEqual(before, self.ok('references')['guides'], 'V1_BANK_UNDO_EXACT')\n        self.ok('line redo')\n        self.ok('line redo')\n        self.assertEqual(after, self.ok('references')['guides'], 'V1_BANK_REDO_EXACT')\n\n\n"
PRODUCT_SOURCE="/* The application owns collection capacity and user-visible ordering. Each\n * bank stores the canonical typed definitions and caches in the unchanged K\n * guide store. A World snapshot can copy the bank directory and stores by\n * value; it never contains pointers into another World. */\nenum { WORLD_GUIDE_BANKS = (WORLD_MAX_GUIDES + GEO_GUIDE_CAPACITY - 1) / GEO_GUIDE_CAPACITY };\ntypedef struct { uint32_t id; unsigned char bank; } WorldGuideSlot;\nstruct WorldGuideStore {\n    GeoGuideStore banks[WORLD_GUIDE_BANKS];\n    WorldGuideSlot slots[WORLD_MAX_GUIDES];\n    size_t count;\n};\n\nstatic size_t app_guides_count(const WorldGuideStore *store)\n{\n    return store ? store->count : 0;\n}\n\nstatic size_t app_guides_index(const WorldGuideStore *store, uint32_t id)\n{\n    size_t count = app_guides_count(store);\n    for (size_t i = 0; i < count; ++i)\n        if (store->slots[i].id == id) return i;\n    return count;\n}\n\nstatic const GuideLine *app_guides_at(const WorldGuideStore *store, size_t index)\n{\n    if (index >= app_guides_count(store)) return NULL;\n    const WorldGuideSlot *slot = &store->slots[index];\n    return geo_guides_find(&store->banks[slot->bank], slot->id);\n}\n\nstatic const GeoGuide *app_guides_find(const WorldGuideStore *store, uint32_t id)\n{\n    return app_guides_at(store, app_guides_index(store, id));\n}\n\nstatic bool app_guides_put(WorldGuideStore *store, const GeoGuide *guide)\n{\n    if (!store || !guide) return false;\n    size_t index = app_guides_index(store, guide->id);\n    if (index < store->count)\n        return geo_guides_put(&store->banks[store->slots[index].bank], guide);\n    if (index >= WORLD_MAX_GUIDES) return false;\n    for (size_t bank = 0; bank < WORLD_GUIDE_BANKS; ++bank) {\n        GeoGuideStore *target = &store->banks[bank];\n        if (geo_guides_count(target) >= GEO_GUIDE_CAPACITY) continue;\n        uint32_t id = guide->id;\n        if (!geo_guides_put(target, guide)) return false;\n        store->slots[index].id = id;\n        store->slots[index].bank = (unsigned char)bank;\n        ++store->count;\n        return true;\n    }\n    return false;\n}\n\nstatic bool app_guides_remove(WorldGuideStore *store, uint32_t id)\n{\n    size_t index = app_guides_index(store, id);\n    size_t count = app_guides_count(store);\n    if (index == count || !geo_guides_remove(&store->banks[store->slots[index].bank], id))\n        return false;\n    memmove(store->slots + index, store->slots + index + 1,\n            (count - index - 1) * sizeof *store->slots);\n    memset(&store->slots[--store->count], 0, sizeof *store->slots);\n    return true;\n}\n\nstatic void app_guides_reset_resolved(WorldGuideStore *store)\n{\n    if (!store) return;\n    for (size_t bank = 0; bank < WORLD_GUIDE_BANKS; ++bank)\n        geo_guides_reset_resolved(&store->banks[bank]);\n}\n\nstatic GeoGuideResult app_guides_evaluate_definition(WorldGuideStore *store, size_t index,\n    const GeoGuide *definition, const GeoFrame *frame, const GeoDatum *datum,\n    GeoLinearResolver resolve, void *state)\n{\n    if (index >= app_guides_count(store))\n        return geo_guides_evaluate_definition(NULL, 0, definition, frame, datum, resolve, state);\n    const WorldGuideSlot *slot = &store->slots[index];\n    GeoGuideStore *bank = &store->banks[slot->bank];\n    const GeoGuide *stored = geo_guides_find(bank, slot->id);\n    if (!stored)\n        return geo_guides_evaluate_definition(NULL, 0, definition, frame, datum, resolve, state);\n    size_t local = (size_t)(stored - geo_guides_values(bank));\n    return geo_guides_evaluate_definition(bank, local, definition, frame, datum, resolve, state);\n}\n\n"
from pathlib import Path
import re
import subprocess
import sys

main = '2676756a2223923df033a6cb94c059e71ae6f114'

def git(*args):
    return subprocess.check_output(['git', *args])

def unique(data, old, new):
    assert data.count(old) == 1, (old, data.count(old))
    return data.replace(old, new, 1)

def write(path, data):
    if path.read_bytes() != data:
        path.write_bytes(data)

native = Path('tests/test_v1_guide_capacity.py')
if sys.argv[1] == 'test':
    raw = native.read_bytes()
    assert b'\r\n' not in raw
    marker = b"\n\nif __name__ == '__main__':"
    write(native, unique(raw, marker, b'\n\n' + TEST_SOURCE.encode() + b"if __name__ == '__main__':"))
    raise SystemExit(0)

assert sys.argv[1] == 'product'
guide_header = Path('geometry-core/kernel/guides.h')
prior = git('show', main + ':' + guide_header.as_posix())
assert b'#define GEO_GUIDE_CAPACITY 16' in prior
assert guide_header.read_bytes().replace(b'#define GEO_GUIDE_CAPACITY 128', b'#define GEO_GUIDE_CAPACITY 16') == prior
write(guide_header, prior)

raw_paths = git('ls-files','-z','--','current_geometry.c','geometry-app/native','geometry-core','geometry-web').split(b'\0')
for raw_path in raw_paths:
    if not raw_path or raw_path.startswith(b'geometry-core/kernel/'):
        continue
    path = Path(raw_path.decode())
    if path.suffix not in ('.c','.h','.inc'):
        continue
    data = path.read_bytes()
    if b'geo.guide_lines' not in data and not b'scene->guides[' in data:
        continue
    data = data.replace(b'.geo.guide_lines', b'.guide_lines').replace(b'->geo.guide_lines', b'->guide_lines')
    data = re.sub(rb'WORLD_NEXT_ID\(([^,\r\n]+),\s*geo_guides_values\((&[^)\r\n]+)\),\s*geo_guides_count\(\2\),\s*(false|true)\)',
                  rb'WORLD_NEXT_ID_AT(\1, app_guides_at(\2,i_), app_guides_count(\2), \3)', data)
    data = re.sub(rb'(?<!&)&geo_guides_values\((&[^)\r\n]+)\)\[([^\]\r\n]+)\]', rb'app_guides_at(\1,\2)', data)
    data = re.sub(rb'geo_guides_values\((&[^)\r\n]+)\)\[([^\]\r\n]+)\]\.', rb'app_guides_at(\1,\2)->', data)
    data = re.sub(rb'(?<!&)&scene->guides\[([^\]\r\n]+)\]', rb'app_guides_at(scene->guides,\1)', data)
    data = re.sub(rb'scene->guides\[([^\]\r\n]+)\]\.', rb'app_guides_at(scene->guides,\1)->', data)
    if path.as_posix() == 'current_geometry.c':
        assert b'\r\n' in data and b'\n' not in data.replace(b'\r\n', b'')
        data=unique(data,b'(gd - geo_guides_values(&app->world->guide_lines))',
                    b'app_guides_index(&app->world->guide_lines,gd->id)')
        data=unique(data,b'.guides = geo_guides_values(&world->guide_lines)',b'.guides = &world->guide_lines')
        data=unique(data,b'    const GuideLine *guides;',b'    const WorldGuideStore *guides;')
        data=unique(data,b'struct World;\r\n',
                    b'typedef struct WorldGuideStore WorldGuideStore;\r\nstatic const GuideLine *app_guides_at(const WorldGuideStore *, size_t);\r\nstruct World;\r\n')
        data,count=re.subn(rb'#define WORLD_MAX_GUIDES[ \t]+GEO_GUIDE_CAPACITY',b'#define WORLD_MAX_GUIDES      128',data)
        assert count==1, count
        data=unique(data,b'    GeoDocument geo;\r\n',b'    GeoDocument geo;\r\n    WorldGuideStore guide_lines;\r\n')
    data = re.sub(rb'\bgeo_guides_(at|count|put|remove|find|reset_resolved|evaluate_definition)\((?=&[^)\r\n]*guide_lines)',rb'app_guides_\1(',data)
    assert b'geo.guide_lines' not in data and b'scene->guides[' not in data, path
    assert not re.search(rb'geo_guides_values\(&[^)\r\n]*guide_lines',data), path
    if path.as_posix() == 'current_geometry.c':
        data=unique(data,b'typedef struct World {\r\n', PRODUCT_SOURCE.encode().replace(b'\n',b'\r\n')+b'typedef struct World {\r\n')
        data=unique(data,b'/* H owns the legacy source spelling; K owns the sole typed definition/cache. */',
                    b'/* H owns legacy source spelling; each K guide bank owns its typed definitions and caches. */')
    write(path,data)
assert not git('diff','--name-only',main,'--','geometry-core/kernel')

reference = Path('geometry-app/native/reference_sources.inc')
data = reference.read_bytes()
needle = b'static bool reference_source_id('
assert data.count(needle)==1
where = data.index(needle)
# Keep APP_SOURCE_LINEAR_DEFINITION and the original token family declared before the adapter.
assert data[:where].count(b'APP_SOURCE_LINEAR_DEFINITION')==1, data[:where]
data=data[:where]+DEFINITION_SOURCE.encode()+data[where:]
data=unique(data,b'geo_linear_definition_sources_register(ctx->sources,&ctx->world->geo.datum_planes,&ctx->world->guide_lines,APP_SOURCE_LINEAR_DEFINITION)',
                 b'app_definition_register(ctx)')
write(reference,data)
model = Path('geometry-app/native/model_sources.inc')
data = model.read_bytes()
write(model,unique(data,b'geo_linear_definition_sources_complete(state->reference.linear_definition_sources)',
                        b'app_definition_complete(&state->reference)'))
