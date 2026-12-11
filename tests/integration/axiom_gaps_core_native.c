/* Observable public K API assertions; no product source is included here. */
#include "geometry.h"
#include "named_values.h"
#include <stdio.h>
#include <string.h>

#define CHECK(condition, description) do { \
    if (!(condition)) { fprintf(stderr, "ASSERT %s\n", description); return 1; } \
} while (0)

static int named_identity(void)
{
    GeoNamedValues *store = geo_named_values_create();
    CHECK(store != NULL, "D6b store creation");
    CHECK(geo_named_values_put(store, "span_long", 37), "D6b declare exact source name");
    const GeoNamedValue *exact = geo_named_values_find(store, "span_long");
    CHECK(exact != NULL && exact->value == 37, "D6b complete name resolves declared value");
    CHECK(geo_named_values_find(store, "span") == NULL,
          "D6b unknown shorter name must not bind to an existing name prefix");
    CHECK(geo_named_values_count(store) == 1, "D6b lookup leaves definitions unchanged");
    geo_named_values_destroy(store);
    puts("PASS D6b exact source name resolved; missing prefix rejected; definitions unchanged");
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    if (!strcmp(argv[1], "D6b")) return named_identity();
    return 2;
}
