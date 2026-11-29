/* Issue #118 review harness: the actual H bridge closure, unchanged, with two
 * test-only controls read from stdin before the bridge sees a line.
 *   harness-revision N        sets the definition revision (boundary tests)
 *   harness-fail-after-ok     after the next reply that has already printed
 *                             a framing-template success prefix, every closure
 *                             allocation fails until the next command line.
 * Compile with -O0 and without _FORTIFY_SOURCE so the macro renames below are
 * plain calls. Linux/POSIX only. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static char *r03h_fgets(char *s,int n,FILE *f);
static int r03h_printf(const char *format,...);
static void *r03h_malloc(size_t n);
static void *r03h_calloc(size_t n,size_t size);
static void *r03h_realloc(void *p,size_t n);
#define fgets r03h_fgets
#define printf r03h_printf
#define malloc r03h_malloc
#define calloc r03h_calloc
#define realloc r03h_realloc
#define GEOMETRY_BRIDGE_ENTRYPOINT r03h_bridge_main
#include "../geometry-web/web_bridge.c"
#undef GEOMETRY_BRIDGE_ENTRYPOINT
#undef fgets
#undef printf
#undef malloc
#undef calloc
#undef realloc
static bool r03h_fail_after_ok,r03h_failing;
static unsigned long r03h_failed;
static const char R03H_OK_PREFIX[]="{\"ok\":true,\"history_changed\":false,\"ownerKey\"";
static char *r03h_fgets(char *s,int n,FILE *f)
{
    for(;;){
        char *line=fgets(s,n,f);
        if(f!=stdin)return line;
        r03h_failing=false;
        if(!line)return line;
        if(!strncmp(line,"harness-revision ",17)){
            g_definition_revision=strtoull(line+17,NULL,10);
            fprintf(stdout,"{\"ok\":true,\"revision\":\"%llu\"}\n",(unsigned long long)g_definition_revision);fflush(stdout);continue;
        }
        if(!strncmp(line,"harness-fail-after-ok",21)){
            r03h_fail_after_ok=true;r03h_failed=0;fputs("{\"ok\":true}\n",stdout);fflush(stdout);continue;
        }
        if(!strncmp(line,"harness-failed",14)){
            fprintf(stdout,"{\"ok\":true,\"failedAllocations\":%lu}\n",r03h_failed);fflush(stdout);continue;
        }
        return line;
    }
}
static int r03h_printf(const char *format,...)
{
    va_list a;va_start(a,format);int r=vprintf(format,a);va_end(a);
    if(r03h_fail_after_ok&&!strncmp(format,R03H_OK_PREFIX,sizeof R03H_OK_PREFIX-1)){r03h_fail_after_ok=false;r03h_failing=true;}
    return r;
}
static void *r03h_malloc(size_t n){if(r03h_failing){++r03h_failed;return NULL;}return malloc(n);}
static void *r03h_calloc(size_t n,size_t size){if(r03h_failing){++r03h_failed;return NULL;}return calloc(n,size);}
static void *r03h_realloc(void *p,size_t n){if(r03h_failing){++r03h_failed;return NULL;}return realloc(p,n);}
int main(void){return r03h_bridge_main();}
