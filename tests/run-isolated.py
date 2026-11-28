#!/usr/bin/env python3
"""Run integration or browser tests against a disposable application/database copy.
Usage: python3 tests/run-isolated.py [integration.py|browser_quotes.py|browser_dashboard.py|security.py|roadmap_sync.py|repository_picker.py|manual_roadmap_sync.py|roadmap_paths.py|browser_ui.py|browser_branding.py|browser_compact.py]
No access to config/local.php or the system MariaDB service.
"""
import os, pathlib, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.request
root=pathlib.Path(__file__).resolve().parents[1]
test=sys.argv[1] if len(sys.argv)>1 else 'browser_quotes.py'
if test not in ('browser_experience.py','bulk_roadmap_sync.py','browser_projects_workspace.py','browser_motion.py','remember_sort.py','browser_roadmap_prompt.py','integration.py','browser_quotes.py','browser_dashboard.py','security.py','browser_features.py','browser_refinements.py','browser_library.py','browser_autocomplete.py','roadmap_sync.py','repository_picker.py','manual_roadmap_sync.py','roadmap_paths.py','browser_ui.py','browser_branding.py','browser_compact.py'): raise SystemExit('Unsupported test')
def port():
 with socket.socket() as s: s.bind(('127.0.0.1',0)); return s.getsockname()[1]
with tempfile.TemporaryDirectory(prefix='preventivi-qa-') as tmp:
 tmp=pathlib.Path(tmp)
 base_path=os.environ.get('PREVENTIVI_TEST_BASE_PATH','/preventivi').rstrip('/')
 if base_path and (not base_path.startswith('/') or any(not part.replace('-','').replace('_','').isalnum() for part in base_path[1:].split('/'))):raise SystemExit('Invalid test base path')
 app=tmp/'web'/base_path.lstrip('/');app.mkdir(parents=True)
 sessions=tmp/'sessions';sessions.mkdir()
 for name in ['index.php','app','assets','database','scripts']:
  src=root/name
  if src.is_dir(): shutil.copytree(src,app/name)
  else: shutil.copy2(src,app/name)
 (app/'storage/logos').mkdir(parents=True);
 (app/'config').mkdir(); data=tmp/'db'; data.mkdir(); dbport=port(); webport=port()
 processes=[]
 try:
  with (tmp/'install.log').open('w') as log:
   subprocess.run(['mariadb-install-db',f'--datadir={data}','--auth-root-authentication-method=normal','--skip-test-db'],stdout=log,stderr=log,check=True)
  processes.append(subprocess.Popen(['mariadbd',f'--datadir={data}',f'--socket={tmp}/db.sock',f'--port={dbport}','--bind-address=127.0.0.1',f'--pid-file={tmp}/db.pid',f'--log-error={tmp}/db.log'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True))
  client=['mariadb',f'--socket={tmp}/db.sock','-uroot']
  for _ in range(100):
   if subprocess.run(client+['-e','SELECT 1'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:break
   time.sleep(.1)
  else: raise RuntimeError('Temporary MariaDB failed to start')
  subprocess.run(client,input="CREATE DATABASE qa; CREATE USER 'qa'@'127.0.0.1' IDENTIFIED BY 'disposable-qa'; GRANT SELECT, INSERT, UPDATE, DELETE ON qa.* TO 'qa'@'127.0.0.1';",text=True,check=True)
  legacy=os.environ.get('PREVENTIVI_TEST_LEGACY_SCHEMA')=='1'
  schema=root/('tests/fixtures/schema-v1.sql' if legacy else 'database/schema.sql')
  subprocess.run(client+['qa'],input=schema.read_text(),text=True,check=True)
  if legacy:
   seed="INSERT INTO clients(name,address,notes) VALUES('Existing client','',''); INSERT INTO projects(client_id,name,description) VALUES(1,'Existing project',''); INSERT INTO tasks(project_id,title,is_done) VALUES(1,'Existing done task',1),(1,'Existing todo task',0);"
   subprocess.run(client+['qa'],input=seed,text=True,check=True)
   migration=(root/'database/migrations/001_personal_projects_task_status.sql').read_text()
   for _ in range(2):subprocess.run(client+['qa'],input=migration,text=True,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
   restored=subprocess.check_output(client+['-N','qa','-e',"SELECT CONCAT(p.name,':',c.name) FROM projects p JOIN clients c ON c.id=p.client_id; SELECT CONCAT(title,':',status) FROM tasks ORDER BY id;"],text=True)
   assert restored.splitlines()==['Existing project:Existing client','Existing done task:completed','Existing todo task:todo'],restored
   print('PASS legacy migration preserves projects/tasks and is repeatable',flush=True)
   subprocess.run(client+['qa'],input='SET FOREIGN_KEY_CHECKS=0; TRUNCATE tasks; TRUNCATE projects; TRUNCATE clients; SET FOREIGN_KEY_CHECKS=1;',text=True,check=True)
  (app/'config/local.php').write_text("<?php return ['db'=>['host'=>'127.0.0.1','port'=>%d,'name'=>'qa','user'=>'qa','password'=>'disposable-qa'],'app'=>['base_path'=>'%s']];"%(dbport,base_path))
  with (tmp/'php.log').open('w') as log:
   processes.append(subprocess.Popen(['php','-d',f'session.save_path={sessions}','-S',f'127.0.0.1:{webport}','-t',str(tmp/'web')],stdout=log,stderr=log,start_new_session=True,env={**os.environ,**({'PHP_CLI_SERVER_WORKERS':'4'} if test in ('security.py','remember_sort.py') else {})}))
   base=f'http://127.0.0.1:{webport}{base_path}'
   for _ in range(50):
    try: urllib.request.urlopen(base+'/').close(); break
    except OSError: time.sleep(.1)
   env={**os.environ,'PREVENTIVI_TEST_BASE_URL':base,'PREVENTIVI_TEST_DISPOSABLE':'1','PREVENTIVI_TEST_APP_DIR':str(app),'PREVENTIVI_TEST_SESSION_DIR':str(sessions),'PREVENTIVI_TEST_DB_SOCKET':str(tmp/'db.sock')}
   subprocess.run([sys.executable,str(root/'tests'/test)],env=env,check=True)
 finally:
  for process in reversed(processes):
   try: os.killpg(process.pid,signal.SIGTERM)
   except ProcessLookupError: pass
   try: process.wait(timeout=10)
   except subprocess.TimeoutExpired: os.killpg(process.pid,signal.SIGKILL);process.wait()
