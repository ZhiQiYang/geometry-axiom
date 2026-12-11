/* H6: inject failures only in the owned canonical stream or stdout flush. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
static FILE *model_temporary;
static int model_fault_is(const char *stage)
{const char *value=getenv("H6_MODEL_OUTPUT_FAULT");return value&&!strcmp(value,stage);}
static FILE *model_fault_tmpfile(void)
{model_temporary=tmpfile();return model_temporary;}
static int model_fault_fclose(FILE *stream)
{
    int owned=stream==model_temporary,result=fclose(stream);
    if(owned){model_temporary=NULL;if(model_fault_is("close")){errno=ENOSPC;return EOF;}}
    return result;
}
static int model_fault_fflush(FILE *stream)
{
    if(stream==stdout&&model_fault_is("stdout")){errno=EIO;return EOF;}
    return fflush(stream);
}
#define tmpfile model_fault_tmpfile
#define fclose model_fault_fclose
#define fflush model_fault_fflush
#include "../geometry-core/model_base.c"
