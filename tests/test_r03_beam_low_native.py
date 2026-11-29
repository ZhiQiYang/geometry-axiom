from __future__ import annotations
import os, re, subprocess, tempfile, unittest
from pathlib import Path

ROOT=Path(os.environ.get('GEOMETRY_R03_BEAM_LOW_ROOT',Path(__file__).resolve().parents[1]))
HEADER=ROOT/'geometry-templates/woodworking/native/flat_ceiling_beam.h'
BRIDGE=ROOT/'geometry-web/framing_template_bridge.inc'

class BeamLowNative(unittest.TestCase):
    def source(self): return HEADER.read_text(encoding='utf-8')
    def function(self):
        source=self.source();marker='static bool wood_flat_beam_low_validate'
        self.assertIn(marker,source,'R03_BEAM_LOW_NATIVE_ENTRY')
        start=source.index(marker);end=source.index('\n}\nstatic bool wood_flat_beam_components',start)+3
        return source[start:end]
    def build(self):
        function=self.function()
        harness=r'''#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef int64_t Coord;
typedef struct { char code[64]; char reason[256]; } WoodFlatPlan;
static bool wood_flat_fail(WoodFlatPlan *p,const char *code,const char *reason){snprintf(p->code,sizeof p->code,"%s",code);snprintf(p->reason,sizeof p->reason,"%s",reason);return false;}
'''+function+r'''
int main(void){
  const int64_t b[4]={0,0,3000,400};int failures=0;
  for(int q=0;q<80;++q){Coord n[2]={q,300},p[4]={0,0,3000,400};WoodFlatPlan plan={0};bool ok=wood_flat_beam_low_validate(b,p,n,6,33,&plan);const char *want=q<39?"BEAM_LOW_OVERLAP":q==39?"OK":"BEAM_LOW_CONTACT";const char *got=ok?"OK":plan.code;if(strcmp(want,got)){fprintf(stderr,"R03_BEAM_LOW_1MM q=%d want=%s got=%s\n",q,want,got);failures++;}}
  for(int i=0;i<4;++i)for(int d=-1;d<=1;d+=2){Coord n[2]={39,300},p[4]={0,0,3000,400};p[i]+=d;WoodFlatPlan plan={0};if(wood_flat_beam_low_validate(b,p,n,6,33,&plan)||strcmp(plan.code,"BEAM_LOW_PLAN")){fprintf(stderr,"R03_BEAM_LOW_PLAN i=%d d=%d code=%s\n",i,d,plan.code);failures++;}}
  printf("R03_BEAM_LOW_NATIVE_SCAN failures=%d\n",failures);return failures?1:0;
}
'''
        td=tempfile.TemporaryDirectory(prefix='r03-beam-low-native-');root=Path(td.name);c=root/'scan.c';exe=root/'scan';c.write_text(harness,encoding='utf-8',newline='\n')
        result=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(c),'-o',str(exe)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        return td,exe
    def test_R03_BEAM_LOW_NATIVE_ONE_MM_SCAN(self):
        td,exe=self.build()
        try:
            result=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,'R03_BEAM_LOW_NATIVE_ONE_MM_SCAN\n'+result.stdout+result.stderr)
            self.assertIn('failures=0',result.stdout)
        finally: td.cleanup()
    def test_R03_BEAM_LOW_POLICY_PAIR_IS_EXPLICIT(self):
        source=self.source()
        self.assertIn('#define WOOD_FLAT_BEAM_LOW_POLICY "4f1114c5dddc8c585fdab64e8c43e31fd6a7003ad897f3a5845dd9351f54339e"',source,'R03_BEAM_LOW_POLICY_PIN')
        self.assertIn('flat-ceiling-beam-low/1;',source,'R03_BEAM_LOW_POLICY_ID_VERSION')

if __name__=='__main__': unittest.main()
