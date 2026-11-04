#!/usr/bin/env python3
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
"""Installer-staged caller-report reuse under the real fixed runtime identity."""
from pathlib import Path
import json,os,pwd,re,shlex,shutil,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
INSTALLER=(ROOT/'installer.sh').read_text()
def function(source,name):
 match=re.search(r'^'+re.escape(name)+r'\(\) \{\n.*?^\}',source,re.M|re.S)
 if not match:raise AssertionError(name)
 return match.group()
class CallerReportCompatibilityTests(unittest.TestCase):
 def setUp(self):
  if os.geteuid()!=0:self.skipTest('Fixed-account permission integration requires root')
  try:self.identity=pwd.getpwnam('aiuser')
  except KeyError:self.skipTest('Fixed runtime account is not provisioned')
  self.temp=tempfile.TemporaryDirectory(prefix='vantage-email-caller-compat.')
  self.base=Path(self.temp.name);self.base.chmod(0o755)
  self.source=self.base/'scanner';self.source.mkdir()
  self.scripts=self.source/'scripts';self.scripts.mkdir()
  for name in ['web_service_discovery.py','emailgrab_common.py']:
   shutil.copyfile(ROOT/'scripts'/name,self.scripts/name)
  original=(ROOT/'run_enumeration.sh').read_text();self.original=original
  self.runtime=self.source/'run_enumeration.sh';self.runtime.write_text(original)
  patch=function(INSTALLER,'patch_emailgrab_runtime_compat')
  script=patch+'\npatch_emailgrab_runtime_compat '+shlex.quote(str(self.runtime))
  result=subprocess.run(['/bin/bash','-c',script],capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stderr)
  self.patched=self.runtime.read_text()
  subprocess.run(['/bin/bash','-n',str(self.runtime)],check=True)
  self.private=self.base/'private';self.private.mkdir();self.private.chmod(0o700)
  os.chown(self.private,self.identity.pw_uid,self.identity.pw_gid)
  self.caller=self.base/'caller';self.caller.mkdir()
  self.bridge=self.base/'parse-report'
  self.bridge.write_text('#!/usr/bin/python3\nimport sys\nsys.path.insert(0,'+repr(str(self.scripts))+')\nfrom web_service_discovery import main\nraise SystemExit(main(sys.argv[2:]))\n')
  self.bridge.chmod(0o755)
 def tearDown(self):
  if hasattr(self,'temp'):self.temp.cleanup()
 def report(self,directory,name,ports,target='vantage-fixture.test'):
  value={'meta':{'target':target,'scan_type':'TCP','exit_code':0},'hosts':[{'status':'up','addresses':[{'addr':'192.0.2.10','addrtype':'ipv4'}],'hostnames':[{'name':target,'type':'user'}],'ports':[{'protocol':'tcp','port':n,'state':'open','service':{'name':'http'}} for n in ports]}]}
  path=directory/name;path.write_text(json.dumps(value));path.chmod(0o644);return path
 def run_case(self,dispatched='1'):
  target=self.private/'ports.tsv';fallback=self.private/'fresh-scan-requested'
  functions='\n'.join(function(self.patched,n) for n in ['parse_web_scan_reports','load_local_portscan_reports','discover_web_open_ports'])
  script='set -e\n'+functions+'\n'
  values={'INVOCATION_DIR':str(self.private),'VANTAGE_CALLER_CWD':str(self.caller),'VANTAGE_DISPATCHED':dispatched,'TARGET_WORK_DIR':str(self.private),'VENV_PY':str(self.bridge),'SCRIPT_DIR':str(self.scripts),'PORTSCAN_BIN':''}
  script+='\n'.join(key+'='+shlex.quote(value) for key,value in values.items())+'\n'
  script+='normalize_target_hostname() { printf "%s" "$1"; }\nprint_status() { :; }\nprint_warning() { :; }\n'
  script+='resolve_nmap_bin() { touch '+shlex.quote(str(fallback))+'; return 1; }\n'
  script+='discover_web_open_ports vantage-fixture.test '+shlex.quote(str(target))+'\n'
  result=subprocess.run(['/usr/sbin/runuser','-u','aiuser','--','/bin/bash'],input=script,capture_output=True,text=True,cwd=self.base)
  return result,target,fallback
 def test_readable_caller_same_target_is_reused(self):
  self.report(self.caller,'host.portscan.json',[80])
  result,ports,fallback=self.run_case()
  self.assertEqual(result.returncode,0,result.stderr)
  self.assertIn('80',ports.read_text());self.assertFalse(fallback.exists())
 def test_nested_private_empty_scan_remains_authoritative(self):
  self.report(self.private,'private.portscan.json',[])
  self.report(self.caller,'caller.portscan.json',[80])
  result,ports,fallback=self.run_case()
  self.assertEqual(result.returncode,0,result.stderr)
  self.assertEqual(ports.read_text(),'');self.assertFalse(fallback.exists())
 def test_other_target_evidence_cannot_seed_scan(self):
  self.report(self.caller,'wrong.portscan.json',[80],target='different.example.test')
  result,ports,fallback=self.run_case()
  self.assertNotEqual(result.returncode,0);self.assertTrue(fallback.exists())
 def test_unreadable_caller_is_not_read_as_root(self):
  self.report(self.caller,'private-caller.portscan.json',[80]);self.caller.chmod(0o700)
  result,ports,fallback=self.run_case()
  self.assertNotEqual(result.returncode,0);self.assertTrue(fallback.exists())
 def test_report_symlink_is_not_followed(self):
  actual=self.report(self.base,'source.portscan.json',[80])
  (self.caller/'linked.portscan.json').symlink_to(actual)
  result,ports,fallback=self.run_case()
  self.assertNotEqual(result.returncode,0);self.assertTrue(fallback.exists())
 def test_source_environment_alone_cannot_enable_caller_reuse(self):
  self.report(self.caller,'caller.portscan.json',[80])
  result,ports,fallback=self.run_case(dispatched='0')
  self.assertNotEqual(result.returncode,0);self.assertTrue(fallback.exists())
 def test_private_patch_is_idempotent_and_original_source_unchanged(self):
  patch=function(INSTALLER,'patch_emailgrab_runtime_compat')
  result=subprocess.run(['/bin/bash','-c',patch+'\npatch_emailgrab_runtime_compat '+shlex.quote(str(self.runtime))],capture_output=True,text=True)
  self.assertEqual(result.returncode,0,result.stderr)
  self.assertEqual(self.runtime.read_text(),self.patched)
  self.assertEqual((ROOT/'run_enumeration.sh').read_text(),self.original)
  self.assertIn('"${payload_root}"',function(INSTALLER,'bundle_emailgrab_archive'))
  self.assertIn('manifest_source_dir="${3:-$SCRIPT_DIR}"',function(INSTALLER,'write_manifest'))
if __name__=='__main__':unittest.main()
# Copyrights to Andrea Bodei 2026-2036 www.andreabodei.com
