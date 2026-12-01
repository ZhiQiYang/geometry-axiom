/* H6: fault the real native output stream, never the expected file bytes. */
#ifdef _WIN32
#undef _WIN32
#endif
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
#include <errno.h>
#if defined(_MSC_VER)
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#endif
static int fault, fired, stream_error;
static FILE *watched;
static FILE *fault_fopen(const char *path,const char *mode)
{
    if(strchr(mode,'w')&&fault==1){fired=1;errno=ENOSPC;return NULL;}
    FILE *out=fopen(path,mode);if(strchr(mode,'w'))watched=out;return out;
}
#if defined(_MSC_VER)
static FILE *fault_wfopen(const wchar_t *path,const wchar_t *mode)
{
    if(wcschr(mode,L'w')&&fault==1){fired=1;errno=ENOSPC;return NULL;}
    FILE *out=_wfopen(path,mode);if(wcschr(mode,L'w'))watched=out;return out;
}
static BOOL fault_replace(LPCWSTR from,LPCWSTR to,DWORD flags)
{
    if(fault==5){fired=1;SetLastError(ERROR_ACCESS_DENIED);return FALSE;}
    BOOL result=MoveFileExW(from,to,flags);
    if(result&&fault==6){FILE *other=_wfopen(from,L"wb");if(other){fputs("OTHER OWNER",other);fclose(other);fired=1;}}
    return result;
}
#define _wfopen fault_wfopen
#define MoveFileExW fault_replace
#endif
static int fault_fprintf(FILE *out,const char *format,...)
{
    if(out==watched&&fault==2){fired=stream_error=1;errno=ENOSPC;return -1;}
    va_list args;va_start(args,format);int n=vfprintf(out,format,args);va_end(args);return n;
}
static int fault_ferror(FILE *out){return (out==watched&&stream_error)||ferror(out);}
static int fault_fflush(FILE *out)
{if(out==watched&&fault==3){fired=1;errno=ENOSPC;return EOF;}return fflush(out);}
static int fault_fclose(FILE *out)
{int tracked=out==watched;int result=fclose(out);if(tracked&&fault==4){fired=1;errno=ENOSPC;return EOF;}return result;}
static int fault_rename(const char *from,const char *to)
{
    if(fault==5){fired=1;errno=EACCES;return -1;}
    int result=rename(from,to);
    if(!result&&fault==6){FILE *other=fopen(from,"wb");if(other){fputs("OTHER OWNER",other);fclose(other);fired=1;}}
    return result;
}
#define fopen fault_fopen
#define fprintf fault_fprintf
#define ferror fault_ferror
#define fflush fault_fflush
#define fclose fault_fclose
#define rename fault_rename
#define main geometry_cli_main
#include "../current_geometry.c"
#undef main
#undef fopen
#undef fprintf
#undef ferror
#undef fflush
#undef fclose
#undef rename
int main(int argc,char **argv)
{
    if(argc!=4)return 2;
    fault=atoi(argv[2]);int ok=0;
    if(!strcmp(argv[3],"svg")){
        Scene scene={0};SceneLayout layout={0};layout.total_w=100;layout.total_h=100;
        ok=emit_svg_three_views(argv[1],&scene,&layout);
    }else if(!strcmp(argv[3],"scene")){
#ifdef GEOMETRY_ATOMIC_OUTPUT_CONTRACT
        World *world=calloc(1,sizeof *world);if(!world)return 2;
        PlacementSurface p={.id=1,.frame={{0,0,0},{1,0,0},{0,1,0},{0,0,1}},.rect={0,0,100,100}};
        if(!app_placement_stage(world,&p)){free(world);return 2;}
        bool marks=g_identity_include_marks;ok=emit_scene_file(argv[1],world);
        if(g_identity_include_marks!=marks){free(world);return 3;}
        free(world);
#else
        /* The pre-fix GDI writer has no portable checked commit boundary. */
        fprintf(stderr,"ASSERT:H6_SCENE_CHECKED_COMMIT_BOUNDARY\n");return 1;
#endif
    }else return 2;
    printf("%d %d\n",ok,fired);return 0;
}
