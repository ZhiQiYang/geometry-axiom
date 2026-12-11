/* Test-only observer for the REAL bridge. No product command or state setter.
 * At input boundaries, compare World bytes and every live history snapshot.
 * Unused ring slots, record rollback scratch and preview allocations are not
 * observable undo/redo history. They are intentionally not called history.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static char *z4_fgets(char *, int, FILE *);
#define fgets z4_fgets
#define GEOMETRY_BRIDGE_ENTRYPOINT z4_product_main
#include "../../geometry-web/web_bridge.c"
#undef fgets
#undef GEOMETRY_BRIDGE_ENTRYPOINT

typedef struct {
    unsigned char *bytes;
    size_t length, snapshot_size, capacity, undo_count, redo_count;
    size_t undo_head, redo_head;
    bool grouping, group_dirty;
    uint64_t revision;
} Z4Pin;
static Z4Pin z4_pin;

static void z4_release(Z4Pin *pin)
{
    free(pin->bytes);
    memset(pin, 0, sizeof *pin);
}

static bool z4_capture(Z4Pin *pin)
{
    const AppHistory *h = &g_history;
    if (!h->capacity || h->undo_count > h->capacity || h->redo_count > h->capacity)
        return false;
    const size_t count = h->undo_count + h->redo_count + (h->grouping ? 1 : 0);
    if (h->snapshot_size && count > (SIZE_MAX - sizeof g_world) / h->snapshot_size)
        return false;
    const size_t length = sizeof g_world + count * h->snapshot_size;
    unsigned char *bytes = malloc(length);
    if (!bytes) return false;
    memcpy(bytes, &g_world, sizeof g_world);
    unsigned char *out = bytes + sizeof g_world;
    for (size_t i = 0; i < h->undo_count; ++i) {
        memcpy(out, h->undo + ((h->undo_head + i) % h->capacity) * h->snapshot_size, h->snapshot_size);
        out += h->snapshot_size;
    }
    for (size_t i = 0; i < h->redo_count; ++i) {
        memcpy(out, h->redo + ((h->redo_head + i) % h->capacity) * h->snapshot_size, h->snapshot_size);
        out += h->snapshot_size;
    }
    if (h->grouping) memcpy(out, h->group_base, h->snapshot_size);
    z4_release(pin);
    *pin = (Z4Pin){.bytes=bytes, .length=length, .snapshot_size=h->snapshot_size,
        .capacity=h->capacity, .undo_count=h->undo_count, .redo_count=h->redo_count,
        .undo_head=h->undo_head, .redo_head=h->redo_head, .grouping=h->grouping,
        .group_dirty=h->group_dirty, .revision=g_definition_revision};
    return true;
}

static void z4_report(const Z4Pin *now, bool compare)
{
    char world_hash[65], history_hash[65];
    geo_sha256(now->bytes, sizeof g_world, world_hash);
    geo_sha256(now->bytes + sizeof g_world, now->length - sizeof g_world, history_hash);
    printf("{\"ok\":true,\"worldBytes\":%zu,\"historyBytes\":%zu,"
        "\"undoCount\":%zu,\"redoCount\":%zu,\"worldSha256\":\"%s\","
        "\"historySha256\":\"%s\"", sizeof g_world, now->length - sizeof g_world,
        now->undo_count, now->redo_count, world_hash, history_hash);
    if (compare) {
        const bool world = !memcmp(z4_pin.bytes, now->bytes, sizeof g_world);
        const bool history = z4_pin.length == now->length &&
            !memcmp(z4_pin.bytes + sizeof g_world, now->bytes + sizeof g_world,
                    now->length - sizeof g_world);
        const bool metadata = z4_pin.snapshot_size == now->snapshot_size &&
            z4_pin.capacity == now->capacity && z4_pin.undo_count == now->undo_count &&
            z4_pin.redo_count == now->redo_count && z4_pin.undo_head == now->undo_head &&
            z4_pin.redo_head == now->redo_head && z4_pin.grouping == now->grouping &&
            z4_pin.group_dirty == now->group_dirty;
        const bool revision = z4_pin.revision == now->revision;
        printf(",\"worldEqual\":%s,\"historyEqual\":%s,\"metadataEqual\":%s,"
            "\"revisionEqual\":%s,\"equal\":%s", world ? "true" : "false",
            history ? "true" : "false", metadata ? "true" : "false",
            revision ? "true" : "false", world && history && metadata && revision ? "true" : "false");
    }
    puts("}");
    fflush(stdout);
}

static char *z4_fgets(char *buffer, int capacity, FILE *stream)
{
    if (stream != stdin) return fgets(buffer, capacity, stream);
    while (fgets(buffer, capacity, stream)) {
        const bool capture = !strcmp(buffer, "__z4_capture\n");
        const bool compare = !strcmp(buffer, "__z4_compare\n");
        if (!capture && !compare) return buffer;
        if (capture) {
            if (!z4_capture(&z4_pin)) { puts("{\"ok\":false,\"error\":\"Z4_CAPTURE_ALLOCATION\"}"); fflush(stdout); }
            else z4_report(&z4_pin, false);
        } else if (!z4_pin.bytes) {
            puts("{\"ok\":false,\"error\":\"Z4_CAPTURE_REQUIRED\"}"); fflush(stdout);
        } else {
            Z4Pin now = {0};
            if (!z4_capture(&now)) { puts("{\"ok\":false,\"error\":\"Z4_COMPARE_ALLOCATION\"}"); fflush(stdout); }
            else z4_report(&now, true);
            z4_release(&now);
        }
    }
    return NULL;
}

int main(void)
{
    const int result = z4_product_main();
    z4_release(&z4_pin);
    return result;
}
