/* Z6 finite-coordinate transport for the existing public geometry kernel.
 *
 * Usage: grid_client start exclusive_end pitch capacity
 * Success writes one JSON array. Empty forward intervals are empty arrays.
 * This client does not expand a sequence, choose ceiling roles, or load a host.
 * It must be linked with the unchanged geometry.c and grid.c translation units.
 */
#include "../../geometry-core/kernel/grid.h"
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

#define Z6_GRID_MAX_CAPACITY 512

static bool parse_integer(const char *text, int64_t *value)
{
    const char *cursor = text;
    char *end = NULL;
    intmax_t parsed;
    if (!cursor || !*cursor) return false;
    if (*cursor == '-') ++cursor;
    if (*cursor < '0' || *cursor > '9') return false;
    if (*cursor == '0' && (cursor[1] || text[0] == '-')) return false;
    for (; *cursor; ++cursor)
        if (*cursor < '0' || *cursor > '9') return false;
    errno = 0;
    parsed = strtoimax(text, &end, 10);
    if (errno == ERANGE || !end || *end
            || parsed < INT64_MIN || parsed > INT64_MAX) return false;
    *value = (int64_t)parsed;
    return true;
}

int main(int argc, char **argv)
{
    int64_t start, end, pitch, capacity;
    GeoLatticeLine lines[Z6_GRID_MAX_CAPACITY];
    GeoLattice lattice;
    GeoLatticeWindow window = {0};
    GeoGridStatus status;
    if (argc != 5) {
        fputs("Z6_GRID_USAGE: expected start exclusive_end pitch capacity\n", stderr);
        return 2;
    }
    if (!parse_integer(argv[1], &start) || !parse_integer(argv[2], &end)
            || !parse_integer(argv[3], &pitch) || !parse_integer(argv[4], &capacity)) {
        fputs("Z6_GRID_INPUT: arguments must be canonical signed 64-bit decimal integers\n", stderr);
        return 2;
    }
    if (!geo_coord_in_range(start) || !geo_coord_in_range(end)
            || pitch <= 0 || !geo_coord_in_range(pitch)
            || capacity < 1 || capacity > Z6_GRID_MAX_CAPACITY) {
        fputs("Z6_GRID_RANGE: bounded coordinates, positive pitch and capacity 1..512 required\n", stderr);
        return 2;
    }
    if (end <= start) {
        puts("[]");
        if (fflush(stdout) != 0) {
            fputs("Z6_GRID_OUTPUT: could not write the complete result\n", stderr);
            return 4;
        }
        return 0;
    }
    /* end > start >= -GEO_COORD_LIMIT proves end - 1 is bounded and safe. */
    lattice = (GeoLattice){start, pitch, 0};
    window.lines = lines;
    window.capacity = (size_t)capacity;
    status = geo_lattice_window(&lattice, start, end - 1,
                                (size_t)capacity, false, &window);
    if (status == GEO_GRID_CAPACITY) {
        fprintf(stderr, "Z6_GRID_CAPACITY: required=%" PRIu64 " capacity=%" PRId64 "\n",
                window.total, capacity);
        return 3;
    }
    if (status != GEO_GRID_OK) {
        fprintf(stderr, "Z6_GRID_CORE: status=%d\n", (int)status);
        return 4;
    }
    putchar('[');
    for (size_t index = 0; index < window.count; ++index)
        printf("%s%" PRId64, index ? "," : "", lines[index].coordinate);
    puts("]");
    if (fflush(stdout) != 0) {
        fputs("Z6_GRID_OUTPUT: could not write the complete result\n", stderr);
        return 4;
    }
    return 0;
}
