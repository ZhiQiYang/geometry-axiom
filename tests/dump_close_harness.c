/* Return an I/O error after closing the actual dump temporary stream. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdio.h>
#include <stdlib.h>
#include <errno.h>
static FILE *dump_temporary;
static FILE *dump_fault_tmpfile(void){dump_temporary=tmpfile();return dump_temporary;}
static int dump_fault_fclose(FILE *stream)
{
    int inject=stream==dump_temporary,result=fclose(stream);
    if(inject){dump_temporary=NULL;errno=ENOSPC;return EOF;}
    return result;
}
static int dump_fault_fflush(FILE *stream)
{if(stream==stdout&&getenv("H6_STDOUT_FLUSH_ERROR")){errno=EIO;return EOF;}return fflush(stream);}
#define tmpfile dump_fault_tmpfile
#define fclose dump_fault_fclose
#define fflush dump_fault_fflush
#include "../geometry-web/web_bridge.c"
