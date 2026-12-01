DEFINITION_SOURCE='/* Bind the unchanged definition provider to an application collection. The\n * private kernel provider implementation is available in this unity build\n * (like GeoDocument\'s value layout above). The adapter only chooses a store;\n * identity, wire encoding, dependencies and result ownership stay in K. */\nstatic const GeoGuideStore *app_definition_guide_bank(const ReferenceEval *ctx, const GeoSourceRef *ref)\n{\n    GeoLinearDefinitionKind kind;\n    uint32_t id;\n    if (!geo_linear_definition_source_decode(ref, &kind, &id) || kind != GEO_LINEAR_DEFINITION_GUIDE)\n        return NULL;\n    size_t index = app_guides_index(ctx->world, id);\n    return index < app_guides_count(ctx->world) ? app_guides_bank(ctx->world, index / GEO_GUIDE_CAPACITY) : NULL;\n}\n\nstatic bool app_definition_describe(void *opaque, const GeoSourceRef *ref, GeoSourceDescriptor *out)\n{\n    ReferenceEval *ctx = opaque;\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    const GeoGuideStore *saved = core->guides;\n    core->guides = app_definition_guide_bank(ctx, ref);\n    bool ok = geo_ld_describe(core, ref, out);\n    core->guides = saved;\n    return ok;\n}\n\nstatic bool app_definition_evaluate(void *opaque, GeoEvalContext *graph, const GeoSourceRef *ref, GeoSourceValue *out)\n{\n    ReferenceEval *ctx = opaque;\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    const GeoGuideStore *saved = core->guides;\n    core->guides = app_definition_guide_bank(ctx, ref);\n    bool ok = geo_ld_evaluate(core, graph, ref, out);\n    core->guides = saved;\n    return ok;\n}\n\nstatic GeoLinearDefinitionSources *app_definition_register(ReferenceEval *ctx)\n{\n    GeoLinearDefinitionSources *core = calloc(1, sizeof *core);\n    if (!core) return NULL;\n    core->graph = ctx->sources;\n    core->datums = &ctx->world->geo.datum_planes;\n    core->guides = &ctx->world->geo.guide_lines;\n    core->token = APP_SOURCE_LINEAR_DEFINITION;\n    GeoSourceProvider provider = {\n        core->token, "core.linear-definition", "geometry.linear-definition/1",\n        ctx, app_definition_describe, app_definition_evaluate\n    };\n    if (!geo_eval_register(ctx->sources, &provider)) {\n        geo_linear_definition_sources_destroy(core);\n        return NULL;\n    }\n    return core;\n}\n\nstatic bool app_definition_complete(ReferenceEval *ctx)\n{\n    GeoLinearDefinitionSources *core = ctx->linear_definition_sources;\n    if (!geo_linear_definition_sources_complete(core)) return false; /* K visits all datum definitions. */\n    size_t count = app_guides_count(ctx->world);\n    for (size_t i = GEO_GUIDE_CAPACITY; i < count; ++i) {\n        GeoSourceValue value;\n        GeoLinearDefinitionKey key;\n        GeoSourceRef ref = geo_linear_definition_source_ref(\n            core->token, GEO_LINEAR_DEFINITION_GUIDE, app_guides_at(ctx->world, i)->id, &key);\n        if (geo_eval_source(ctx->sources, ref, GEO_DEPENDENCY_DEFINITION_REQUIRED, &value) != GEO_SOURCE_OK)\n            return false;\n    }\n    return true;\n}\n\n'
TEST_SOURCE="    def test_V1_product_capacity_keeps_reviewed_kernel_bytes(self):\n        import subprocess\n        from test_geo314_commit_paths import REVIEWED_KERNEL_TREE\n\n        root = Path(__file__).resolve().parents[1]\n        actual = subprocess.check_output(\n            ['git', 'rev-parse', 'HEAD:geometry-core/kernel'], cwd=root, text=True\n        ).strip()\n        self.assertEqual(REVIEWED_KERNEL_TREE, actual, 'V1_REVIEWED_KERNEL_TREE')\n        self.full_guides()\n        before = self.ok('references')['guides']\n        # Delete an early guide and reuse its physical bank slot. The new\n        # guide appears last in authored order, never in the vacant old slot.\n        self.ok('line delete guide 4')\n        self.ok('line guide 129 101 u spec:replacement')\n        after = self.ok('references')['guides']\n        self.assertEqual([row for row in before if row['id'] != 4], after[:-1],\n                         'V1_BANK_FREE_SLOT_PRESERVES_AUTHORED_ORDER')\n        self.assertEqual((129, 200, 'spec:replacement'),\n                         (after[-1]['id'], after[-1]['off'], after[-1]['expression']),\n                         'V1_BANK_REFILL_HAS_NATIVE_CACHE')\n        self.ok('line undo')\n        self.ok('line undo')\n        self.assertEqual(before, self.ok('references')['guides'], 'V1_BANK_UNDO_EXACT')\n        self.ok('line redo')\n        self.ok('line redo')\n        self.assertEqual(after, self.ok('references')['guides'], 'V1_BANK_REDO_EXACT')\n\n\n"
PRODUCT_SOURCE='/* Keep the original kernel guide store as the first bank. World extends its\n * capacity with additional, identically typed stores. Every bank except the\n * final occupied bank stays full, so authored order is also physical order. */\nstatic const GeoGuideStore *app_guides_bank(const World *w, size_t bank)\n{\n    return bank == 0 ? &w->geo.guide_lines : &w->extra_guide_banks[bank - 1];\n}\n\nstatic GeoGuideStore *app_guides_mutable_bank(World *w, size_t bank)\n{\n    return bank == 0 ? &w->geo.guide_lines : &w->extra_guide_banks[bank - 1];\n}\n\nstatic size_t app_guides_count(const World *w)\n{\n    if (!w) return 0;\n    size_t count = 0;\n    for (size_t bank = 0; bank < WORLD_GUIDE_BANK_COUNT; ++bank) {\n        size_t used = geo_guides_count(app_guides_bank(w, bank));\n        count += used;\n        if (used < GEO_GUIDE_CAPACITY) break;\n    }\n    return count;\n}\n\nstatic const GuideLine *app_guides_at(const World *w, size_t i)\n{\n    if (!w || i >= WORLD_MAX_GUIDES) return NULL;\n    return geo_guides_at(app_guides_bank(w, i / GEO_GUIDE_CAPACITY), i % GEO_GUIDE_CAPACITY);\n}\n\nstatic size_t app_guides_index(const World *w, uint32_t id)\n{\n    size_t n = app_guides_count(w);\n    for (size_t i = 0; i < n; ++i)\n        if (app_guides_at(w, i)->id == id) return i;\n    return n;\n}\n\nstatic const GuideLine *app_guides_find(const World *w, uint32_t id)\n{\n    return app_guides_at(w, app_guides_index(w, id));\n}\n\nstatic bool app_guides_put(World *w, const GeoGuide *g)\n{\n    if (!w || !g) return false;\n    size_t i = app_guides_index(w, g->id);\n    return i < WORLD_MAX_GUIDES && geo_guides_put(app_guides_mutable_bank(w, i / GEO_GUIDE_CAPACITY), g);\n}\n\nstatic bool app_guides_remove(World *w, uint32_t id)\n{\n    size_t n = app_guides_count(w);\n    size_t i = app_guides_index(w, id);\n    if (i == n) return false;\n    size_t bank = i / GEO_GUIDE_CAPACITY;\n    GeoGuideStore *dst = app_guides_mutable_bank(w, bank);\n    if (!geo_guides_remove(dst, id)) return false;\n    /* Shift the first definition of each following bank over one position.\n     * K copies the complete typed definition and its evaluation cache. */\n    while (++bank * GEO_GUIDE_CAPACITY < n) {\n        GeoGuideStore *src = app_guides_mutable_bank(w, bank);\n        const GeoGuide *first = geo_guides_at(src, 0);\n        uint32_t moved = first->id;\n        if (!geo_guides_put(dst, first) || !geo_guides_remove(src, moved)) return false;\n        dst = src;\n    }\n    return true;\n}\n\nstatic void app_guides_reset_resolved(World *w)\n{\n    if (!w) return;\n    for (size_t bank = 0; bank < WORLD_GUIDE_BANK_COUNT; ++bank)\n        geo_guides_reset_resolved(app_guides_mutable_bank(w, bank));\n}\n\nstatic GeoGuideResult app_guides_evaluate_definition(World *w, size_t i,\n    const GeoGuide *g, const GeoFrame *frame, const GeoDatum *datum,\n    GeoLinearResolver resolve, void *state)\n{\n    GeoGuideStore *bank = w && i < WORLD_MAX_GUIDES\n        ? app_guides_mutable_bank(w, i / GEO_GUIDE_CAPACITY) : NULL;\n    return geo_guides_evaluate_definition(bank, i % GEO_GUIDE_CAPACITY, g, frame, datum, resolve, state);\n}\n\n'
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
    data = re.sub(rb'(?<!&)&scene->guides\[([^\]\r\n]+)\]', rb'scene_guide_at(scene,\1)', data)
    data = re.sub(rb'scene->guides\[([^\]\r\n]+)\]\.', rb'scene_guide_at(scene,\1)->', data)
    if path.as_posix() == 'current_geometry.c':
        assert b'\r\n' in data and b'\n' not in data.replace(b'\r\n', b'')
        data=unique(data,b'(gd - geo_guides_values(&app->world->guide_lines))',
                    b'app_guides_index(&app->world->guide_lines,gd->id)')
        data=unique(data,b'    const GuideLine *guides;',b'    const GuideLine *guides;')
        # Preserve borrowed flat data for standalone demo scenes.
        data=unique(data,b'struct World;\r\n',b'struct World;\r\nstatic const GuideLine *app_guides_at(const struct World *, size_t);\r\n')
        data=unique(data,b'} Scene;',b'} Scene;\r\n\r\nstatic const GuideLine *scene_guide_at(const Scene *scene, size_t i)\r\n{\r\n    return scene->domain_world ? app_guides_at(scene->domain_world, i) : &scene->guides[i];\r\n}\r\n')
        data=unique(data,b'.guides = geo_guides_values(&world->guide_lines)',b'.guides = NULL')
        data,count=re.subn(rb'#define WORLD_MAX_GUIDES[ \t]+GEO_GUIDE_CAPACITY',b'#define WORLD_MAX_GUIDES      APP_GUIDE_CAPACITY\r\n#define WORLD_GUIDE_BANK_COUNT ((WORLD_MAX_GUIDES + GEO_GUIDE_CAPACITY - 1) / GEO_GUIDE_CAPACITY)',data)
        assert count==1
        data=unique(data,b'    GeoDocument geo;\r\n',b'    GeoDocument geo;\r\n    GeoGuideStore extra_guide_banks[WORLD_GUIDE_BANK_COUNT - 1];\r\n')
    data = re.sub(rb'\bgeo_guides_(at|count|put|remove|find|reset_resolved|evaluate_definition)\((?=&[^)\r\n]*guide_lines)',rb'app_guides_\1(',data)
    # Convert borrowed guide-store expressions to the owning World pointer.
    data = re.sub(rb'&([A-Za-z_]\w*(?:(?:->|\.)\w+)*?)->guide_lines\b',rb'\1',data)
    data = re.sub(rb'&([A-Za-z_]\w*(?:(?:->|\.)\w+)*?)\.guide_lines\b',rb'&\1',data)
    assert not re.search(rb'geo_guides_values\(&[^)\r\n]*guide_lines',data), path
    if path.as_posix() == 'current_geometry.c':
        data=unique(data,b'} World;\r\n',b'} World;\r\n\r\n'+PRODUCT_SOURCE.encode().replace(b'\n',b'\r\n'))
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
data=unique(data,b'geo_linear_definition_sources_register(ctx->sources,&ctx->world->geo.datum_planes,ctx->world,APP_SOURCE_LINEAR_DEFINITION)',
                 b'app_definition_register(ctx)')
write(reference,data)
model = Path('geometry-app/native/model_sources.inc')
data = model.read_bytes()
write(model,unique(data,b'geo_linear_definition_sources_complete(state->reference.linear_definition_sources)',
                        b'app_definition_complete(&state->reference)'))

document=Path('geometry-app/native/document.h')
data=document.read_bytes()
data=unique(data,b'AppGuideText guide_texts[GEO_GUIDE_CAPACITY]', b'AppGuideText guide_texts[APP_GUIDE_CAPACITY]')
data=unique(data,b'#include "definition_texts.h"\n',b'#include "definition_texts.h"\n\n#define APP_GUIDE_CAPACITY 128\n')
write(document,data)
reference_state=Path('geometry-core/references.inc')
data=reference_state.read_bytes()
data=unique(data,b'GeoAxisPosition guide_values[GEO_GUIDE_CAPACITY]',b'GeoAxisPosition guide_values[APP_GUIDE_CAPACITY]')
data=unique(data,b'bool guide_values_valid[GEO_GUIDE_CAPACITY]',b'bool guide_values_valid[APP_GUIDE_CAPACITY]')
write(reference_state,data)
