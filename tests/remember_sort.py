#!/usr/bin/env python3
"""Persistent login and project ordering; disposable app/database only."""
import concurrent.futures, copy, http.cookiejar, json, os, re, subprocess, time, urllib.parse, urllib.request
base = os.environ.get('PREVENTIVI_TEST_BASE_URL', '').rstrip('/')
app = os.environ.get('PREVENTIVI_TEST_APP_DIR', '')
sessions = os.environ.get('PREVENTIVI_TEST_SESSION_DIR', '')
if os.environ.get('PREVENTIVI_TEST_DISPOSABLE') != '1' or not app.startswith('/tmp/preventivi-qa-'):
    raise SystemExit('Temporary isolated runner required')
passed = 0

def check(ok, message):
    global passed
    assert ok, message
    passed += 1
    print('PASS', message, flush=True)

def php(code, data=''):
    return subprocess.check_output(['php', '-d', f'session.save_path={sessions}', '-r', code], input=data, text=True)

def sql(statement):
    code = "define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';db()->exec(stream_get_contents(STDIN));"
    php(code, statement)

def records():
    code = "define('STUDIO_APP',true);require getenv('PREVENTIVI_TEST_APP_DIR').'/app/bootstrap.php';echo json_encode(db()->query(\"SELECT setting_key,setting_value FROM settings WHERE setting_key LIKE 'auth:remember:%'\")->fetchAll(PDO::FETCH_KEY_PAIR));"
    return json.loads(php(code))

def patch_session(sid, values):
    code = "session_name('preventivi_session');session_id(" + repr(sid) + ");session_start();foreach(json_decode(stream_get_contents(STDIN),true) as $k=>$v){$_SESSION[$k]=$v;}session_write_close();"
    php(code, json.dumps(values))

class Client:
    def __init__(self, token=None):
        self.jar = http.cookiejar.CookieJar()
        if token:
            self.jar.set_cookie(copy.copy(token))
        self.http = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
    def get(self, page='dashboard', **params):
        response = self.http.open(base + '/index.php?' + urllib.parse.urlencode({'page': page, **params}))
        return response, response.read().decode()
    def csrf(self):
        return re.search(r'name="csrf" value="([^"]+)"', self.get()[1]).group(1)
    def post(self, action, csrf=None, **data):
        request = {'action': action, 'csrf': self.csrf() if csrf is None else csrf, **data}
        response = self.http.open(base + '/index.php', urllib.parse.urlencode(request).encode())
        return response, response.read().decode()
    def cookie(self, name='preventivi_remember'):
        return next((cookie for cookie in self.jar if cookie.name == name), None)
    def sid(self):
        return self.cookie('preventivi_session').value
    def login(self, remember=True):
        return self.post('login', **credentials, **({'remember': '1'} if remember else {}))

credentials = {'email': 'remember@example.test', 'password': 'temporary-remember-password-123'}
a = Client()
a.post('setup_admin', name='Admin QA', **credentials)
check(a.cookie() is None, 'setup does not silently opt into persistent login')
a.post('logout')
check('Ricordami per 30 giorni' in a.get()[1], 'explicit opt-in shown on login')
_, html = a.post('login', remember='1', email=credentials['email'], password='wrong')
check('Email o password errata' in html and a.cookie() is None and not records(), 'failed login creates no persistent token')
a.login(False)
check(a.cookie() is None, 'ordinary password login keeps a session cookie only')
old_session = a.sid()
check('Bentornato' in Client().get()[1], 'closing a browser without remember requires login')
a.post('logout')
a.login()
token = copy.copy(a.cookie())
check(token is not None and re.fullmatch('[a-f0-9]{32}:[a-f0-9]{64}', urllib.parse.unquote(token.value)), 'remember cookie contains random selector and validator')
check(not token.discard and 29 * 86400 < token.expires - time.time() <= 30 * 86400, 'persistent cookie expires in 30 days')
check(token.path == urllib.parse.urlparse(base).path.rstrip('/') + '/' and token.has_nonstandard_attr('HttpOnly') and token.get_nonstandard_attr('SameSite') == 'Lax', 'persistent cookie is HttpOnly, SameSite and scoped to installation')
selector, validator = urllib.parse.unquote(token.value).split(':')
key = 'auth:remember:' + selector
check(len(records()) == 1 and validator not in records()[key] and credentials['password'] not in records()[key], 'database stores no raw validator or password')
original_csrf = a.csrf()
b = Client(token)
_, html = b.get('projects')
check('Ordina progetti per' in html and b.sid() != a.sid(), 'fresh browser session restores authentication and regenerates session ID')
check(b.csrf() != original_csrf, 'restored authentication has a new CSRF token')
check('Una buona giornata' in b.get('login')[1], 'authenticated visit to login returns to dashboard')
check(b.cookie().value != token.value and b.cookie().expires == token.expires, 'restore rotates validator without extending 30-day deadline')
_, html = b.post('save_client', csrf=original_csrf, name='SHOULD NOT SAVE')
check('Sessione scaduta' in html, 'CSRF token from the previous session is rejected')
# Both requests start with exactly the same pre-rotation cookie and no PHP session.
fresh_token = copy.copy(b.cookie())
def restore(_):
    client = Client(fresh_token)
    return client, client.get()[1]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    concurrent_results = list(pool.map(restore, range(2)))
check(all('Una buona giornata' in html for _, html in concurrent_results), 'parallel browser requests can restore the same token safely')
current_client = next(client for client, _ in concurrent_results if client.cookie().value != fresh_token.value)
current_token = copy.copy(current_client.cookie())
patch_session(current_client.sid(), {'last_activity': 1})
check('Una buona giornata' in current_client.get()[1], 'remember restores after 30 minutes of inactivity')
patch_session(current_client.sid(), {'authenticated_at': 1})
check('Una buona giornata' in current_client.get()[1], 'remember restores after the ordinary eight-hour session limit')
# A POST after expiry still requires fresh CSRF, even when remember succeeds.
stale = current_client.csrf()
patch_session(current_client.sid(), {'last_activity': 1})
_, html = current_client.post('save_client', csrf=stale, name='EXPIRED POST SHOULD FAIL')
check('Sessione scaduta' in html, 'expired authenticated POST does not bypass CSRF during automatic login')
# Grace covers concurrent requests only; an older token cannot rotate backwards.
value = records()[key]
expiry, record = value.split(':', 1)
record = json.loads(record)
record['previous_until'] = 1
sql("UPDATE settings SET setting_value=" + "'" + expiry + ':' + json.dumps(record) + "' WHERE setting_key='" + key + "'")
check('Bentornato' in Client(token).get()[1] and key in records(), 'old validator cannot be replayed after rotation grace or delete the valid token')
for value in ['malformed', selector + ':' + '0' * 64]:
    invalid = copy.copy(token)
    invalid.value = value
    check('Bentornato' in Client(invalid).get()[1] and key in records(), 'malformed or forged remember cookie rejected without revoking valid access')
# Independent devices keep their own remembered access.
d = Client()
d.login()
device_token = copy.copy(d.cookie())
logout_token = copy.copy(current_client.cookie())
current_client.post('logout')
check(key not in records() and 'Bentornato' in Client(logout_token).get()[1], 'logout revokes server token so a copied cookie cannot log back in')
check('Una buona giornata' in Client(device_token).get()[1], 'logout leaves a separately authorized device available')
# Logging in without remember revokes the token already held by that browser.
a.login()
optout_key = 'auth:remember:' + urllib.parse.unquote(a.cookie().value).split(':')[0]
a.login(False)
check(a.cookie() is None and optout_key not in records(), 'unchecking remember revokes the old remembered login')
a.post('logout')
a.login()
expired_token = copy.copy(a.cookie())
expired_key = 'auth:remember:' + urllib.parse.unquote(expired_token.value).split(':')[0]
sql("UPDATE settings SET setting_value=CONCAT('1:',SUBSTRING(setting_value,LOCATE(':',setting_value)+1)) WHERE setting_key='" + expired_key + "'")
check('Bentornato' in Client(expired_token).get()[1] and expired_key not in records(), 'server expiry rejects and removes expired token regardless of browser expiry')
a.login()
password_token = copy.copy(a.cookie())
password_key = 'auth:remember:' + urllib.parse.unquote(password_token.value).split(':')[0]
sql("UPDATE users SET password_hash='changed-password-hash' WHERE id=1")
check('Bentornato' in Client(password_token).get()[1] and password_key not in records(), 'changing password invalidates remembered credentials')
# a retains a valid ordinary session: use it for ordering tests.
sql("""INSERT INTO projects(id,name,status,description,due_date) VALUES
(1,'Pochi urgenti','active','','2026-11-20'),
(2,'Molti senza data','paused','',NULL),
(3,'Scaduto completato','completed','','2026-11-01'),
(4,'Solo assenti','active','','2026-12-30'),
(5,'Nessun task','active','',NULL),
(6,'Pari task','active','','2026-12-01');
INSERT INTO tasks(id,project_id,title,is_done,status) VALUES
(1,1,'Da fare',0,'todo'),(2,1,'Finito',1,'completed'),
(3,2,'Uno',0,'todo'),(4,2,'Due',0,'in_progress'),(5,2,'Tre',0,'todo'),
(6,4,'Assente uno',0,'todo'),(7,4,'Assente due',0,'in_progress'),
(8,4,'Assente tre',0,'todo'),(9,4,'Assente quattro',0,'todo'),
(10,6,'Pari uno',0,'todo');
INSERT INTO project_repositories(project_id,owner,repo) VALUES(4,'qa','example');
INSERT INTO roadmap_task_links(project_id,task_id,external_id,position,is_missing) VALUES
(4,6,'M1',1,1),(4,7,'M2',2,1),(4,8,'M3',3,1),(4,9,'M4',4,1);""")

def project_ids(html):
    return re.findall(r'<details class="card project-card" id="project-(\d+)"', html)

_, html = a.get('projects', sort='status')
check(project_ids(html) == ['1','6','4','5','2','3'], 'original default order preserves status priority and deadline')
_, html = a.get('projects', sort='tasks')
check(project_ids(html) == ['2','1','6','3','4','5'], 'remaining tasks sorted descending across all project states, ties by date and undated last')
check(re.search(r'id="project-4".*?<div class="project-remaining"><strong>0</strong>', html, re.S), 'missing Git tasks count as zero remaining')
check(re.search(r'id="project-1".*?<div class="project-remaining"><strong>1</strong>', html, re.S), 'completed tasks excluded from remaining count')
check(project_ids(a.get('projects')[1]) == ['2','1','6','3','4','5'], 'selected ordering remembered when returning to projects')
_, html = a.get('projects', sort='deadline')
check(project_ids(html) == ['3','1','6','4','5','2'], 'deadline ascending includes overdue projects and puts undated projects last')
check('method="get"' in html and 'name="sort"' in html and '>Ordina</button>' in html, 'sorting has a native form usable without JavaScript')
for invalid in ['DROP TABLE projects', '', ['tasks']]:
    params = {'sort[]': 'tasks'} if isinstance(invalid, list) else {'sort': invalid}
    check(project_ids(a.get('projects', **params)[1]) == ['1','6','4','5','2','3'], 'invalid ordering falls back safely to original order')
# Legacy databases without Git tables still support task sorting.
socket = os.environ['PREVENTIVI_TEST_DB_SOCKET']
assert socket.startswith('/tmp/preventivi-qa-')
subprocess.run(['mariadb', '--socket=' + socket, '-uroot', 'qa', '-e',
                'DROP TABLE roadmap_task_links; DROP TABLE project_repositories;'], check=True)
check(project_ids(a.get('projects', sort='tasks')[1])[0] == '4', 'sorting works when Git integration tables are absent')
print(f'{passed} persistent-login and sorting checks passed.')
