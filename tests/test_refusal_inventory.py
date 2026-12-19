"""Z4 scanner's independent source fixtures; no product rejection is simulated."""
from pathlib import Path
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest

SCANNER = Path(__file__).parent / "diagnostics" / "z4_refusal_inventory.py"
spec = importlib.util.spec_from_file_location("z4_refusal_inventory", SCANNER)
inventory = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = inventory
spec.loader.exec_module(inventory)


class RefusalInventoryTests(unittest.TestCase):
    def scan(self,source,path="unit.c"):
        return inventory.scan_text(path,source,{"D1","D16a","I8","I8a","I54","R43"})

    def test_comments_strings_and_prototypes_are_not_emissions(self):
        source = '''/* eng_bridge_error("FAKE", "comment"); */
static void eng_bridge_error(const char *code, const char *message);
const char *example = "eng_bridge_error(\\\"FAKE\\\", \\\"string\\\")";
void real(void) {
  // scene_error(path, line, "not executable");
  if (!valid) eng_bridge_error("STALE", "來源已變更；" "請重新預覽。");
}
'''
        sites,candidates,gaps=self.scan(source)
        self.assertEqual([(x["emitter"],x["codes"],x["function"]) for x in sites],[("eng_bridge_error",["STALE"],"real")],"Z4_INVENTORY_EXECUTABLE_CALLS_ONLY")
        self.assertEqual(sites[0]["message_literals"],["STALE","來源已變更；請重新預覽。"])
        self.assertEqual(gaps,[])

    def test_multiline_nested_arguments_keep_code_and_message(self):
        sites,_,_=self.scan('''void run(void) {
eng_bridge_error(
  choose(a, b),
  reason[0] ? reason : "D1: outside range"
);
}''')
        self.assertEqual(len(sites),1)
        self.assertEqual(sites[0]["code_expression"],"choose(a, b)")
        self.assertIn('reason[0] ? reason',sites[0]["message_expression"])
        self.assertEqual(sites[0]["ssot"][0]["clause"],"D1")
        self.assertEqual(sites[0]["zero_write"],"未確認；須逐案比較正式場景、修訂號、配號與歷史")

    def test_c_crlf_and_non_ascii_escape_preserved(self):
        source='void run(void) {\r\nscene_error(p, n, "缺少來源\\n請重新選面");\r\n}\r\n'
        sites,_,gaps=self.scan(source)
        self.assertEqual(sites[0]["line"],2)
        self.assertEqual(sites[0]["message_literals"],["缺少來源\n請重新選面"])
        self.assertEqual(sites[0]["literal_language"],"contains-chinese")
        self.assertEqual(gaps,[])

    def test_js_regex_and_documentation_do_not_fake_a_throw(self):
        source='''function apply(input) {
 const example = "throw new Error('FAKE')";
 const rx = /throw new Error\\('FAKE'\\)/;
 if (!input) throw new Error('請先選擇承載面。');
}'''
        sites,_,gaps=self.scan(source,"unit.js")
        self.assertEqual(len(sites),1)
        self.assertEqual(sites[0]["emitter"],"throw")
        self.assertEqual(sites[0]["function"],"apply")
        self.assertEqual(sites[0]["message_literals"],["請先選擇承載面。"])
        self.assertEqual(gaps,[])

    def test_template_expressions_are_explicit_blind_spots(self):
        sites,_,gaps=self.scan('const x = `${sideEffect()}`;\nthrow Error(`缺少 ${name}`);',"unit.js")
        self.assertEqual(len(sites),1)
        self.assertEqual([x["kind"] for x in gaps],["template-interpolation","template-interpolation"])
        self.assertIn("未確認",sites[0]["user_visible_text"])

    def test_python_ast_distinguishes_docstring_raise_and_guards(self):
        source='''"""raise ValueError('FAKE')"""
def apply(value):
    # raise RuntimeError("FAKE")
    if value is None:
        raise ValueError("MISSING", "請先填尺寸")
    else:
        if value < 0:
            raise ValueError("RANGE")
'''
        sites,_,gaps=self.scan(source,"unit.py")
        self.assertEqual(len(sites),2)
        self.assertEqual(sites[0]["trigger_context"]["guards"],["value is None"])
        self.assertEqual(sites[1]["trigger_context"]["guards"],["not (value is None)","value < 0"])
        self.assertEqual(sites[0]["codes"],["MISSING"])
        self.assertEqual(gaps,[])

    def test_python_return_failure_and_silent_result_separated(self):
        source='''def apply(flag):
    if flag:
        return {"ok": False, "code": "STALE", "message": "請重新預覽"}
    return False
'''
        sites,candidates,_=self.scan(source,"unit.py")
        self.assertEqual([x["kind"] for x in sites],["failure-response"])
        self.assertEqual([x["kind"] for x in candidates],["silent-result-or-propagation"])
        self.assertIn("STALE",sites[0]["codes"])

    def test_symbolic_native_failure_is_not_silently_lost(self):
        sites,candidates,_=self.scan('int run(void){if(!den)return GEO_EXACT_DIVISION_NOT_EXACT;return 0;}')
        self.assertEqual(sites,[])
        self.assertEqual([x["kind"] for x in candidates],["symbolic-status-return","silent-result-or-propagation"])
        self.assertIn("GEO_EXACT_DIVISION_NOT_EXACT",candidates[0]["source"])

    def test_known_kernel_status_records_symbolic_code_expression(self):
        sites,_,_=self.scan('bool run(void){return geo_parameter_error(error,GEO_PARAMETER_CYCLE,p,f);}')
        self.assertEqual(len(sites),1)
        self.assertEqual(sites[0]["code_expression"],"GEO_PARAMETER_CYCLE")
        self.assertEqual(sites[0]["message_literals"],[])
        self.assertEqual(sites[0]["literal_language"],"dynamic-or-absent")

    def test_r386_is_not_fabricated_as_an_axiom_clause(self):
        sites,_,_=self.scan('void run(void){eng_bridge_error("R386_NATIVE_EXACT_EXPECTED","D16a / I8a: condition failed");}')
        self.assertEqual([x["clause"] for x in sites[0]["ssot"]],["D16a","I8a"])
        self.assertEqual(sites[0]["codes"],["R386_NATIVE_EXACT_EXPECTED"])

    def test_unknown_named_wrappers_and_status_calls_stay_candidates(self):
        sites,candidates,_=self.scan('function run(){mystery_error(x);setStatus("完成");}',"unit.js")
        self.assertEqual(sites,[])
        self.assertEqual([x["kind"] for x in candidates],["unreviewed-error-wrapper","status-or-log-call"])
        self.assertTrue(all("未確認" in x["recoverability"] for x in candidates))

    def test_local_throwing_wrapper_has_separate_call_and_implementation(self):
        source='function fail(code,message){throw Error(message);} function run(){fail("MISSING","請先選面");}'
        sites,_,_=self.scan(source,"unit.js")
        self.assertEqual([x["kind"] for x in sites],["exception","local-throwing-wrapper"])
        self.assertEqual(sites[1]["codes"],["MISSING"])
        message_only=self.scan('function fail(message){throw Error(message);} function run(){fail("請先選面");}',"unit.js")[0]
        self.assertIn("未確認",message_only[1]["code_expression"],"Do not mistake a message argument for a code")

    def test_ids_survive_message_and_line_changes_but_not_code_changes(self):
        a=self.scan('void run(){eng_bridge_error("TOKEN","bad");}')[0][0]
        b=self.scan('\n\nvoid run(){eng_bridge_error("TOKEN","候選無效，請重新預覽。");}')[0][0]
        c=self.scan('void run(){eng_bridge_error("STALE","bad");}')[0][0]
        self.assertEqual(a["id"],b["id"])
        self.assertNotEqual(a["id"],c["id"])
        repeated=self.scan('void run(){eng_bridge_error("TOKEN","a");eng_bridge_error("TOKEN","b");}')[0]
        self.assertEqual(len({r["id"] for r in repeated}),2)

    def test_unbalanced_or_unparseable_source_is_reported(self):
        _,_,c_gaps=self.scan('void run(){eng_bridge_error("TOKEN","bad");')
        _,_,py_gaps=self.scan('def broken(\n',"unit.py")
        self.assertIn("unclosed-delimiter",[x["kind"] for x in c_gaps])
        self.assertEqual(py_gaps[0]["kind"],"python-parse-failure")

    def test_html_only_executable_script_and_event_handlers_are_scanned(self):
        source='''<p>throw Error('FAKE')</p>
<!-- <script>throw Error('FAKE')</script> -->
<script type="application/json">{"example":"throw Error('FAKE')"}</script>
<script>
function run(){throw Error('缺少來源');}
</script>
<button onclick="alert('請先選面')">選面</button>
'''
        sites,candidates,_=self.scan(source,"unit.html")
        self.assertEqual([(x["emitter"],x["line"]) for x in sites],[("throw",5)])
        self.assertEqual([(x["emitter"],x["line"]) for x in candidates],[("alert",7)])
        self.assertEqual(sites[0]["html_origin"],"inline-script")
        self.assertEqual(candidates[0]["html_origin"],"inline-event-handler")

    def test_inventory_uses_git_ref_and_excludes_historical_test_sources(self):
        with tempfile.TemporaryDirectory(prefix="z4-inventory-") as directory:
            root=Path(directory)/"repo"
            root.mkdir()
            def put(path,body):
                file=root/path
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_text(body,encoding="utf-8")
            def git(*args):
                result=subprocess.run(["git",*args],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10,check=True)
                return result.stdout.decode().strip()
            put("公理層.md","**D1 世界座標**\nI8 重宣告\n")
            put("geometry-web/app.js","function run(){throw Error('old');}\n")
            put("geometry-web/evidence/archive.js","throw Error('HISTORICAL');\n")
            put("tests/test_example.py","raise ValueError('TEST_ONLY')\n")
            put("tests/registry_example.py","raise ValueError('R386_EXAMPLE')\n")
            fragment={"schema":"geometry-architecture-entry/1","collection":"sources","entry":{"path":"geometry-web/app.js","language":"javascript","layer":"H","purpose":"fixture product"}}
            put(inventory.MANIFEST+"sources/app.json",json.dumps(fragment))
            git("init","-q")
            git("add",".")
            git("-c","user.name=Fixture","-c","user.email=fixture@example.invalid","commit","-qm","fixture")
            ref=git("rev-parse","HEAD")
            put("geometry-web/app.js","function run(){throw Error('new');}\n")
            before=inventory.inventory(root,ref,30)
            current=inventory.inventory(root,None,30)
            self.assertEqual(before["source_ref"],ref)
            self.assertEqual(before["summary"]["runtime_verified_sites"],0)
            self.assertEqual(before["summary"]["site_roles"],{"product":1,"developer-tool":1})
            self.assertEqual(before["summary"]["excluded_files"],2)
            self.assertIn("old",before["sites"][0]["message_literals"])
            self.assertIn("new",current["sites"][0]["message_literals"])
            self.assertNotEqual(before["source_set_sha256"],current["source_set_sha256"])
            self.assertEqual(before["ssot_defined_clauses"],["D1","I8"])


if __name__=="__main__":
    unittest.main(verbosity=2)
