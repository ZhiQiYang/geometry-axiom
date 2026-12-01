/* Complete a same-directory temporary file before replacing the destination.
 * A failed write/flush/close/rename leaves the old directory entry intact.
 * This is an atomic replacement boundary, not a power-loss durability claim. */
#define GEOMETRY_ATOMIC_OUTPUT_CONTRACT 1
#if defined(_WIN32) || defined(_MSC_VER)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <unistd.h>
#endif
typedef struct { FILE *stream; char *temporary; const char *destination; } AtomicOutput;

#if defined(_WIN32) || defined(_MSC_VER)
static bool atomic_output_wide(const char *path, WCHAR *wide, size_t capacity)
{return MultiByteToWideChar(CP_UTF8,MB_ERR_INVALID_CHARS,path,-1,wide,(int)capacity)>0;}
#endif
static bool atomic_output_regular_destination(const char *path)
{
#if defined(_WIN32) || defined(_MSC_VER)
    WCHAR wide[32768];struct _stat64 info;
    if(!atomic_output_wide(path,wide,sizeof wide/sizeof *wide))return false;
    if(_wstat64(wide,&info)!=0)return errno==ENOENT;
    return (info.st_mode&_S_IFMT)==_S_IFREG;
#else
    struct stat info;if(stat(path,&info)!=0)return errno==ENOENT;
    return S_ISREG(info.st_mode);
#endif
}
static FILE *atomic_output_create(const char *path)
{
#if defined(_WIN32) || defined(_MSC_VER)
    WCHAR wide[32768];if(!atomic_output_wide(path,wide,sizeof wide/sizeof *wide))return NULL;
    return _wfopen(wide,L"wbx");
#else
    return fopen(path,"wbx");
#endif
}
static void atomic_output_remove(const char *path)
{
#if defined(_WIN32) || defined(_MSC_VER)
    WCHAR wide[32768];if(atomic_output_wide(path,wide,sizeof wide/sizeof *wide))_wremove(wide);
#else
    remove(path);
#endif
}
static bool atomic_output_replace(const char *from,const char *to)
{
#if defined(_WIN32) || defined(_MSC_VER)
    WCHAR source[32768],destination[32768];
    if(!atomic_output_wide(from,source,sizeof source/sizeof *source)||
       !atomic_output_wide(to,destination,sizeof destination/sizeof *destination))return false;
    return MoveFileExW(source,destination,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)!=0;
#else
    return rename(from,to)==0;
#endif
}
static void atomic_output_discard(AtomicOutput *output)
{
    if(output->stream){fclose(output->stream);output->stream=NULL;}
    if(output->temporary){atomic_output_remove(output->temporary);free(output->temporary);output->temporary=NULL;}
}
static bool atomic_output_begin(AtomicOutput *output,const char *path)
{
    static unsigned long serial;
    memset(output,0,sizeof *output);
    if(!path||!*path||!atomic_output_regular_destination(path))return false;
    size_t size=strlen(path)+80;char *temporary=malloc(size);if(!temporary)return false;
#if defined(_WIN32) || defined(_MSC_VER)
    unsigned long process=(unsigned long)GetCurrentProcessId();
#else
    unsigned long process=(unsigned long)getpid();
#endif
    for(unsigned attempt=0;attempt<128;++attempt){
        snprintf(temporary,size,"%s.tmp-%lu-%lu",path,process,++serial);
        FILE *out=atomic_output_create(temporary);
        if(out){output->stream=out;output->temporary=temporary;output->destination=path;return true;}
        if(errno!=EEXIST)break;
    }
    free(temporary);return false;
}
static bool atomic_output_finish(AtomicOutput *output)
{
    bool failed=!output->stream||ferror(output->stream)!=0;
    if(output->stream){
        if(fflush(output->stream)!=0||ferror(output->stream)!=0)failed=true;
        if(fclose(output->stream)!=0)failed=true;
        output->stream=NULL;
    }
    if(!failed){
        if(!atomic_output_regular_destination(output->destination)||
           !atomic_output_replace(output->temporary,output->destination))failed=true;
        else {free(output->temporary);output->temporary=NULL;}
    }
    atomic_output_discard(output);return !failed;
}
