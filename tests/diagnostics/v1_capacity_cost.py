#!/usr/bin/env python3
"""Measure the actual World layout and warmed full-value copies, not an ABI proxy.

Run against pinned and patched trees on the same machine. The probe intentionally
does not time validation, serialization, a transaction, or the product stack gate.
Output is evidence only; it never edits formal CI cost/expected registries.
"""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import statistics
import subprocess
import tempfile
import time

PROBE = r'''
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "geometry-core/kernel/internal/document.h"
#include "geometry-app/native/document.h"
WORLD_DECLARATION
static double seconds(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) exit(3);
    return (double)t.tv_sec + (double)t.tv_nsec / 1e9;
}
static void *(*volatile copy_world)(void *,const void *,size_t)=memcpy;
int main(void) {
    const size_t iterations=128, batches=7;
    unsigned char *a=malloc(sizeof(World)), *b=malloc(sizeof(World));
    if(!a||!b) return 2;
    memset(a,0x39,sizeof(World));memset(b,0,sizeof(World));
    for(size_t i=0;i<16;++i)copy_world(b,a,sizeof(World));
    printf("{\"world_bytes\":%zu,\"geo_bytes\":%zu,\"wood_bytes\":%zu,\"app_bytes\":%zu,"
           "\"guide_capacity\":%u,\"guide_bytes\":%zu,\"guide_text_bytes\":%zu,"
           "\"guide_store_bytes\":%zu,\"history_slots_66_bytes\":%zu,"
           "\"candidate_two_worlds_bytes\":%zu,\"iterations_per_batch\":%zu,\"samples_ms\":[",
           sizeof(World),sizeof(GeoDocument),sizeof(WoodDocument),sizeof(AppDocument),
           (unsigned)GEO_GUIDE_CAPACITY,sizeof(GeoGuide),sizeof(AppGuideText),
           sizeof(GeoGuideStore),66*sizeof(World),2*sizeof(World),iterations);
    unsigned long long checksum=0;
    for(size_t batch=0;batch<batches;++batch) {
        double start=seconds();
        for(size_t i=0;i<iterations;++i){
            a[(batch*iterations+i)%sizeof(World)]++;
            copy_world(b,a,sizeof(World));
            checksum+=b[(batch*iterations+i)%sizeof(World)];
        }
        double ms=(seconds()-start)*1000.0/(double)iterations;
        printf("%s%.9f",batch?",":"",ms);
    }
    printf("],\"checksum\":%llu}\n",checksum);
    free(a);free(b);return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--label', required=True)
    parser.add_argument('--cc', default='cc')
    args = parser.parse_args()
    root = args.root.resolve()
    source = (root / 'current_geometry.c').read_bytes()
    match = re.search(rb'typedef struct World\s*\{.*?\}\s*World;', source, re.S)
    if not match:
        raise SystemExit('exact World declaration missing')
    code = PROBE.replace('WORLD_DECLARATION', match.group().decode('utf-8'))
    report = {'schema': 'v1-world-copy-probe/1', 'label': args.label,
              'platform': platform.platform(), 'machine': platform.machine(),
              'source_sha256': hashlib.sha256(source).hexdigest(),
              'guide_header_sha256': hashlib.sha256((root / 'geometry-core/kernel/guides.h').read_bytes()).hexdigest(),
              'world_declaration': match.group().decode('utf-8'),
              'measurement_scope': 'warmed in-process memcpy only; no product transaction or cold IO'}
    cpuinfo = Path('/proc/cpuinfo')
    if cpuinfo.exists():
        report['cpu_model'] = next((row.split(':', 1)[1].strip() for row in cpuinfo.read_text().splitlines() if row.startswith('model name')), 'unknown')
    with tempfile.TemporaryDirectory(prefix='v1-cost-') as folder:
        folder = Path(folder)
        src, binary = folder / 'probe.c', folder / 'probe'
        src.write_text(code, encoding='utf-8')
        command = [args.cc, '-std=c11', '-O2', '-fstack-usage', '-I'+str(root),
                   '-I'+str(root / 'geometry-core/kernel'), str(src), '-o', str(binary)]
        start = time.monotonic()
        built = subprocess.run(command, capture_output=True, text=True)
        report.update(build_command=command, build_exit=built.returncode,
                      build_stdout=built.stdout, build_stderr=built.stderr)
        if built.returncode == 0:
            run = subprocess.run([str(binary)], capture_output=True, text=True)
            report.update(run_exit=run.returncode, run_stdout=run.stdout, run_stderr=run.stderr,
                          binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest())
            if run.returncode == 0:
                report['measurement'] = json.loads(run.stdout)
                report['measurement']['median_ms'] = statistics.median(report['measurement']['samples_ms'])
        report['probe_stack_usage'] = {p.name:p.read_text() for p in folder.glob('*.su')}
        report['elapsed_seconds_including_build'] = time.monotonic() - start
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report.get('build_exit') or report.get('run_exit', 1)


if __name__ == '__main__':
    raise SystemExit(main())
