/* Y7 test-only observer. Production dispatch and candidate code are included
 * unchanged. Only exact observer commands read from stdin are intercepted.
 * A single heap snapshot covers the complete live World and the logical active
 * undo/redo entries, including their padding bytes. Inactive ring slots and
 * record/unrecord scratch are deliberately outside the claim. The group base
 * is active only while grouping. No observation mutates any product global.
 *
 * This exposes native candidate state, not the browser's editor lease. Tests
 * must call the public cancel route to prove it is reachable; the observer
 * does not synthesize a cancellation or an owner assertion for the product.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static char *y7_observer_fgets(char *, int, FILE *);
#define fgets y7_observer_fgets
#define GEOMETRY_BRIDGE_ENTRYPOINT y7_product_bridge_main
#include "../geometry-web/web_bridge.c"
#undef GEOMETRY_BRIDGE_ENTRYPOINT
#undef fgets

typedef struct {
    unsigned char *world, *undo, *redo, *group_base;
    size_t world_bytes, snapshot_size, capacity;
    size_t undo_count, redo_count, undo_head, redo_head;
    bool grouping, group_dirty;
    uint64_t revision, identity_next_serial, identity_pending_count;
    unsigned char identity_epoch[16];
    bool identity_epoch_set, identity_serial_exhausted;
} Y7Snapshot;

static Y7Snapshot *y7_snapshot;

static void y7_free_snapshot(Y7Snapshot *s)
{
    if (!s) return;
    free(s->world); free(s->undo); free(s->redo); free(s->group_base); free(s);
}

static const unsigned char *y7_history_slot(const unsigned char *stack,
    size_t head, size_t logical_index)
{
    return stack + g_history.snapshot_size *
        ((head + logical_index) % g_history.capacity);
}

static unsigned char *y7_capture_stack(const unsigned char *stack,
    size_t head, size_t count)
{
    if (!count) return NULL;
    if (count > SIZE_MAX / g_history.snapshot_size) return NULL;
    unsigned char *copy = malloc(count * g_history.snapshot_size);
    if (!copy) return NULL;
    for (size_t i = 0; i < count; ++i)
        memcpy(copy + i * g_history.snapshot_size,
            y7_history_slot(stack, head, i), g_history.snapshot_size);
    return copy;
}

static bool y7_stack_equal(const unsigned char *saved,
    const unsigned char *current, size_t head, size_t count)
{
    for (size_t i = 0; i < count; ++i)
        if (memcmp(saved + i * g_history.snapshot_size,
            y7_history_slot(current, head, i), g_history.snapshot_size)) return false;
    return true;
}

static const char *y7_bool(bool value) { return value ? "true" : "false"; }

static void y7_write_history_fields(void)
{
    printf("\"undo_count\":%zu,\"redo_count\":%zu,\"undo_head\":%zu,\"redo_head\":%zu,"
        "\"capacity\":%zu,\"world_bytes\":%zu,\"snapshot_bytes\":%zu,"
        "\"grouping\":%s,\"group_dirty\":%s,\"revision\":\"%llu\"",
        g_history.undo_count, g_history.redo_count, g_history.undo_head,
        g_history.redo_head, g_history.capacity, sizeof g_world,
        g_history.snapshot_size, y7_bool(g_history.grouping),
        y7_bool(g_history.group_dirty), (unsigned long long)g_definition_revision);
}

static void y7_capture(void)
{
    if (!g_history.snapshot_size || !g_history.capacity ||
        g_history.undo_count > g_history.capacity ||
        g_history.redo_count > g_history.capacity) {
        fputs("{\"ok\":false,\"code\":\"Y7_HISTORY_SHAPE\"}\n", stdout); return;
    }
    Y7Snapshot *s = calloc(1, sizeof *s);
    if (!s) goto failed;
    s->world_bytes = sizeof g_world;
    s->world = malloc(s->world_bytes);
    s->snapshot_size = g_history.snapshot_size; s->capacity = g_history.capacity;
    s->undo_count = g_history.undo_count; s->redo_count = g_history.redo_count;
    s->undo_head = g_history.undo_head; s->redo_head = g_history.redo_head;
    s->grouping = g_history.grouping; s->group_dirty = g_history.group_dirty;
    s->undo = y7_capture_stack(g_history.undo, s->undo_head, s->undo_count);
    s->redo = y7_capture_stack(g_history.redo, s->redo_head, s->redo_count);
    if (s->grouping) s->group_base = malloc(s->snapshot_size);
    if (!s->world || (s->undo_count && !s->undo) ||
        (s->redo_count && !s->redo) || (s->grouping && !s->group_base)) {
        y7_free_snapshot(s); goto failed;
    }
    memcpy(s->world, &g_world, s->world_bytes);
    if (s->grouping) memcpy(s->group_base, g_history.group_base, s->snapshot_size);
    s->revision = g_definition_revision;
    s->identity_next_serial = g_identity_next_serial;
    s->identity_pending_count = g_identity_pending_count;
    s->identity_epoch_set = g_identity_epoch_set;
    s->identity_serial_exhausted = g_identity_serial_exhausted;
    memcpy(s->identity_epoch, g_identity_epoch, sizeof s->identity_epoch);
    y7_free_snapshot(y7_snapshot); y7_snapshot = s;
    fputs("{\"ok\":true,\"schema\":\"y7-native-observer/1\",\"captured\":true,", stdout);
    y7_write_history_fields();
    printf(",\"captured_bytes\":%zu}\n", s->world_bytes +
        (s->undo_count + s->redo_count + (s->grouping ? 1u : 0u)) * s->snapshot_size);
    return;
failed:
    fputs("{\"ok\":false,\"code\":\"Y7_OBSERVER_MEMORY\"}\n", stdout);
}

static void y7_compare(void)
{
    const Y7Snapshot *s = y7_snapshot;
    if (!s) { fputs("{\"ok\":false,\"code\":\"Y7_NO_CAPTURE\"}\n", stdout); return; }
    bool shape = s->snapshot_size == g_history.snapshot_size &&
        s->capacity == g_history.capacity;
    bool controls = shape && s->undo_count == g_history.undo_count &&
        s->redo_count == g_history.redo_count && s->undo_head == g_history.undo_head &&
        s->redo_head == g_history.redo_head && s->grouping == g_history.grouping &&
        s->group_dirty == g_history.group_dirty;
    bool undo = shape && s->undo_count == g_history.undo_count &&
        y7_stack_equal(s->undo, g_history.undo, g_history.undo_head, s->undo_count);
    bool redo = shape && s->redo_count == g_history.redo_count &&
        y7_stack_equal(s->redo, g_history.redo, g_history.redo_head, s->redo_count);
    bool group = s->grouping == g_history.grouping && (!s->grouping ||
        (shape && !memcmp(s->group_base, g_history.group_base, s->snapshot_size)));
    bool identity_session = s->identity_next_serial == g_identity_next_serial &&
        s->identity_epoch_set == g_identity_epoch_set &&
        s->identity_serial_exhausted == g_identity_serial_exhausted &&
        !memcmp(s->identity_epoch, g_identity_epoch, sizeof s->identity_epoch);
    /* Reserved-but-uncommitted identity serials shape the next allocation, so
     * they are reported on their own: a legal preview may reserve them, while
     * a rejection, save or failed cancel must leave them exactly as captured. */
    bool identity_pending = s->identity_pending_count == g_identity_pending_count;
    bool world = s->world_bytes == sizeof g_world &&
        !memcmp(s->world, &g_world, sizeof g_world);
    printf("{\"ok\":true,\"schema\":\"y7-native-observer/1\",\"world_equal\":%s,"
        "\"history_equal\":%s,\"history_controls_equal\":%s,\"undo_equal\":%s,"
        "\"redo_equal\":%s,\"group_base_equal\":%s,\"revision_equal\":%s,"
        "\"identity_session_equal\":%s,\"identity_pending_equal\":%s,"
        "\"identity_pending_before\":\"%llu\",\"identity_pending_after\":\"%llu\",", y7_bool(world),
        y7_bool(controls && undo && redo && group), y7_bool(controls), y7_bool(undo),
        y7_bool(redo), y7_bool(group), y7_bool(s->revision == g_definition_revision),
        y7_bool(identity_session), y7_bool(identity_pending),
        (unsigned long long)s->identity_pending_count,
        (unsigned long long)g_identity_pending_count);
    y7_write_history_fields(); fputs("}\n", stdout);
}

static void y7_write_candidate(const AppWorldCandidate *candidate)
{
    if (!candidate || !candidate->control) { fputs("null", stdout); return; }
    GeoCandidate *core = app_candidate_core(candidate->control);
    printf("{\"id\":\"%llu\",\"state\":%d,\"sealed\":%s}",
        (unsigned long long)geo_candidate_id(core), (int)geo_candidate_state(core),
        y7_bool(candidate->control->sealed));
}

static void y7_history(void)
{
    fputs("{\"ok\":true,\"schema\":\"y7-native-observer/1\",", stdout);
    y7_write_history_fields();
    printf(",\"pending\":%s,\"preview\":{\"ready\":%s,\"valid\":%s,\"token\":%u,"
        "\"engineering_batch\":%s,\"assembly_batch\":%s,\"profile_batch\":%s,"
        "\"finish_batch\":%s,\"definition_import\":%s,\"timber_batch\":%s,"
        "\"pair_batch\":%s,\"pf6_batch\":%s,\"command\":",
        y7_bool(g_preview.ready || g_load_ready || g_pair_interactive.active),
        y7_bool(g_preview.ready), y7_bool(g_preview.valid), g_preview.token,
        y7_bool(g_preview.engineering_batch), y7_bool(g_preview.assembly_batch),
        y7_bool(g_preview.profile_batch), y7_bool(g_preview.finish_batch),
        y7_bool(g_preview.definition_import), y7_bool(g_preview.timber_batch),
        y7_bool(g_preview.pair_batch), y7_bool(g_preview.pf6_batch));
    js_string(g_preview.command); fputs(",\"candidate\":", stdout);
    y7_write_candidate(g_preview.transaction);
    printf("},\"load\":{\"ready\":%s,\"token\":%u,\"candidate\":",
        y7_bool(g_load_ready), g_load_token);
    y7_write_candidate(g_load_transaction);
    printf("},\"pair_active\":%s,\"framing\":{\"token\":%u,\"owner\":",
        y7_bool(g_pair_interactive.active), g_framing_token);
    js_string(g_framing_owner);
    printf("},\"identity_session\":{\"epoch_set\":%s,\"next_serial\":\"%llu\","
        "\"serial_exhausted\":%s,\"pending_count\":\"%llu\"}}\n",
        y7_bool(g_identity_epoch_set), (unsigned long long)g_identity_next_serial,
        y7_bool(g_identity_serial_exhausted), (unsigned long long)g_identity_pending_count);
}

static bool y7_exact_command(const char *line, const char *command)
{
    size_t n = strlen(command);
    return !strncmp(line, command, n) &&
        (!line[n] || !strcmp(line + n, "\n") || !strcmp(line + n, "\r\n"));
}

#ifdef Y7_JUDGE_MUTANT_PENDING_LEAK
/* Judge withdrawal only, never in the real observer: after any product
 * "*-cancel" command returns, leave one identity serial reserved. Nothing else
 * changes, so only the pending-count judgement can notice it (Y522-2). */
static bool y7_mutant_leak_next;
#endif
static char *y7_observer_fgets(char *buffer, int capacity, FILE *stream)
{
    for (;;) {
#ifdef Y7_JUDGE_MUTANT_PENDING_LEAK
        if (stream == stdin && y7_mutant_leak_next) {
            g_identity_pending_count = 1; y7_mutant_leak_next = false;
        }
#endif
        char *result = fgets(buffer, capacity, stream);
        if (!result || stream != stdin) return result;
        if (y7_exact_command(buffer, "y7-capture")) y7_capture();
        else if (y7_exact_command(buffer, "y7-compare")) y7_compare();
        else if (y7_exact_command(buffer, "y7-history")) y7_history();
        else {
#ifdef Y7_JUDGE_MUTANT_PENDING_LEAK
            if (strstr(buffer, "-cancel ")) y7_mutant_leak_next = true;
#endif
            return result;
        }
        fflush(stdout);
    }
}

int main(void)
{
    int result = y7_product_bridge_main();
    y7_free_snapshot(y7_snapshot); y7_snapshot = NULL;
    return result;
}
