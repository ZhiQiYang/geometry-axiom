/* Build this entrypoint explicitly for the #381 experiment. Even here the
 * default mode is full; only GEOMETRY_381_REVALIDATE_MODE=incremental opts in. */
#define GEO381_INCREMENTAL_PROTOTYPE 1
#define GEOMETRY_BRIDGE_ENTRYPOINT geo381_bridge_main
#include "../../../../geometry-web/web_bridge.c"
int main(void)
{
    int status=geo381_bridge_main();
    geo381_write_stats();
    return status;
}
