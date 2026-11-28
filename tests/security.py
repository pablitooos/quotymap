#!/usr/bin/env python3
"""Security regression. Run ONLY using tests/run-isolated.py security.py."""
import concurrent.futures, http.cookiejar, json, os, re, subprocess, urllib.parse, urllib.request
base=os.environ.get('PREVENTIVI_TEST_BASE_URL','').rstrip('/')
app=os.environ.get('PREVENTIVI_TEST_APP_DIR','');sessions=os.environ.get('PREVENTIVI_TEST_SESSION_DIR','')
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE')!='1' or not app.startswith('/tmp/preventivi-qa-') or not sessions.startswith('/tmp/preventivi-qa-'):raise SystemExit('Temporary isolated runner required')
passed=0

def check(ok,message):
 global passed
 assert ok,message
 passed+=1;print('PASS',message,flush=True)
def sql(statement):
 code="define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';db()->exec(stream_get_contents(STDIN));"
 subprocess.run(['php','-d',f'session.save_path={sessions}','-r',code],input=statement,text=True,check=True,stdout=subprocess.DEVNULL)
def patch_session(sid,values):
 code="session_name('preventivi_session');session_id(getenv('QA_SID'));session_start();foreach(json_decode(stream_get_contents(STDIN),true) as $k=>$v){$_SESSION[$k]=$v;}session_write_close();"
 subprocess.run(['php','-d',f'session.save_path={sessions}','-r',code],input=json.dumps(values),text=True,check=True,env={**os.environ,'QA_SID':sid})
class Client:
 def __init__(self):
  self.jar=http.cookiejar.CookieJar();self.http=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
 def get(self,path='index.php?page=dashboard',headers=None):
  response=self.http.open(urllib.request.Request(base+'/'+path,headers=headers or {}));return response,response.read().decode()
 def token(self):return re.search(r'name="csrf" value="([^"]+)"',self.get()[1]).group(1)
 def post(self,action,csrf=None,headers=None,**data):
  data={'action':action,'csrf':self.token() if csrf is None else csrf,**data}
  response=self.http.open(urllib.request.Request(base+'/index.php',urllib.parse.urlencode(data).encode(),headers or {}));return response,response.read().decode()
 def sid(self):return next(c.value for c in self.jar if c.name=='preventivi_session')
credentials={'email':'qa@example.test','password':'temporary-security-password-123'}
a=Client();response,html=a.get();initial=a.sid()
check('Crea il tuo unico account' in html,'initial setup available')
cookie=response.headers.get('Set-Cookie','').lower();check('httponly' in cookie and 'samesite=lax' in cookie,'HTTP-only SameSite cookie')
check(next(iter(a.jar)).path==(urllib.parse.urlparse(base).path.rstrip('/')+'/'),'session cookie scoped to installation path')
secure_probe="define('STUDIO_APP',true);$_SERVER['HTTPS']='on';$_SERVER['SCRIPT_NAME']='/secure/index.php';require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';echo json_encode(session_get_cookie_params());"
probe=subprocess.check_output(['php','-d',f'session.save_path={sessions}','-r',secure_probe],text=True)
check(json.loads(probe)['secure'] is True,'HTTPS flag enables secure cookies')
check('no-store' in response.headers.get('Cache-Control',''),'authenticated pages not cached')
check(response.headers.get('X-Frame-Options')=='DENY' and "frame-ancestors 'none'" in response.headers.get('Content-Security-Policy',''),'frame embedding denied')
_,html=a.post('setup_admin',name='Admin QA',**credentials);check('Una buona giornata' in html and a.sid()!=initial,'setup rotates session ID')
_,html=a.post('setup_admin',name='Other Admin',email='other@example.test',password='temporary-password-456');check('già configurato' in html,'second administrator rejected')
forged=Client();_,html=forged.get(headers={'Cookie':'preventivi_session=attackerchosenid1234567890'});check(forged.sid()!='attackerchosenid1234567890' and 'Bentornato' in html,'strict mode rejects fabricated session ID')
_,html=forged.post('save_client',name='Unauthorized');check('Bentornato' in html,'anonymous mutation rejected')
_,html=a.post('save_client',csrf='invalid',name='CSRF Client');check('Sessione scaduta' in html,'CSRF mutation rejected')
_,html=a.get('index.php?page[]=quotes');check('Una buona giornata' in html,'malformed route handled safely')
old=a.sid();token=a.token();a.post('logout');check(a.sid()!=old,'logout destroys old session cookie')
replay=Client();_,html=replay.get(headers={'Cookie':'preventivi_session='+old});check('Bentornato' in html,'old authenticated session cannot be replayed')
# Five distinct cookie jars, different email addresses and forged forwarding headers.
for n in range(5):
 c=Client();_,html=c.post('login',email=f'unknown{n}@example.test',password='wrong',headers={'X-Forwarded-For':f'192.0.2.{n+1}'})
 check('Email o password errata' in html,f'failed attempt {n+1} counted across cookies')
c=Client();_,html=c.post('login',**credentials,headers={'X-Forwarded-For':'198.51.100.99'});check('Troppi tentativi' in html,'valid password blocked after shared IP limit, forwarding header ignored')
# Simulate the expiry in the TEST DB rather than sleeping 15 minutes.
sql("UPDATE settings SET setting_value='1:5' WHERE setting_key LIKE 'auth:ip:%'")
_,html=c.post('login',**credentials);check('Una buona giornata' in html,'expired rate limit allows login')
old=c.sid();c.post('logout');d=Client();_,html=d.post('login',**credentials);check('Una buona giornata' in html and d.sid()!=old,'successful login clears failure count and rotates ID')
# Force real persisted session timestamps using the isolated PHP session directory.
patch_session(d.sid(),{'last_activity':1});_,html=d.get();check('Bentornato' in html and 'Sessione scaduta' in html,'idle session expires on server')
_,html=d.post('login',**credentials);patch_session(d.sid(),{'authenticated_at':1});_,html=d.get();check('Bentornato' in html,'absolute session lifetime enforced')
_,html=d.post('login',**credentials);old=d.sid();patch_session(old,{'rotated_at':1});_,html=d.get();check('Una buona giornata' in html and d.sid()!=old,'active sessions rotate periodically')
# A stale token must fail after logout/new authentication.
d.post('logout');d.post('login',**credentials);_,html=d.post('save_client',csrf=token,name='Stale CSRF');check('Sessione scaduta' in html,'pre-login CSRF token invalidated')
patch_session(d.sid(),{'app_context':'/different-project/app'});_,html=d.get();check('Bentornato' in html,'session from another application is rejected')
d.post('login',**credentials)
d.post('logout')
# Database locks reserve attempts atomically, independent of session locks.
def concurrent_attempt(n):
 client=Client();return client.post('login',email='parallel@example.test',password='wrong')[1]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(concurrent_attempt,range(8)))
check(sum('Email o password errata' in h for h in results)==5 and sum('Troppi tentativi' in h for h in results)==3,'parallel cookie-independent attempts obey limit')
check('Bentornato' in d.get()[1],'failed concurrent login does not authenticate')
print(f'{passed} security checks passed. Base path: '+urllib.parse.urlparse(base).path)
