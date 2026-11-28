<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
// Bind authentication to this installation, even with a shared PHP session store.
const AUTH_APP_CONTEXT = __DIR__;
const AUTH_IDLE_SECONDS = 1800;
const AUTH_MAX_SECONDS = 28800;
const AUTH_ROTATE_SECONDS = 900;
const AUTH_LOGIN_WINDOW = 900;
const AUTH_LOGIN_LIMIT = 5;
const AUTH_REMEMBER_SECONDS = 30 * 86400;
const AUTH_REMEMBER_COOKIE = 'preventivi_remember';
const AUTH_REMEMBER_GRACE = 60;

function auth_remember_cookie(string $value, int $expires): void {
    $cookie=session_get_cookie_params();
    setcookie(AUTH_REMEMBER_COOKIE,$value,['expires'=>$expires,'path'=>$cookie['path'],'secure'=>$cookie['secure'],'httponly'=>true,'samesite'=>'Lax']);
}
function auth_remember_parts(): ?array {
    $value=$_COOKIE[AUTH_REMEMBER_COOKIE]??null;
    if (!is_string($value)||!preg_match('/\A([a-f0-9]{32}):([a-f0-9]{64})\z/D',$value,$matches)) return null;
    return [$matches[1],$matches[2]];
}
function auth_remember_hash(string $validator): string {
    return hash('sha256',AUTH_APP_CONTEXT."\0".$validator);
}
function auth_remember_record(string $value): ?array {
    $parts=explode(':',$value,2);
    $record=json_decode($parts[1]??'',true);
    if (!ctype_digit($parts[0])||!is_array($record)||!is_int($record['user_id']??null)||
        !is_string($record['hash']??null)||!is_string($record['password']??null)) return null;
    $record['expires']=(int)$parts[0];
    return $record;
}
function auth_forget_remembered(): void {
    // The authenticated session remembers its selector even if the browser lost the cookie.
    $selector=$_SESSION['remember_selector']??null;
    if (is_string($selector)&&preg_match('/\A[a-f0-9]{32}\z/D',$selector)) {
        $delete=db()->prepare('DELETE FROM settings WHERE setting_key=?');
        $delete->execute(['auth:remember:'.$selector]);
    }
    $parts=auth_remember_parts();
    if ($parts&&$parts[0]!==$selector) {
        $key='auth:remember:'.$parts[0];
        $select=db()->prepare('SELECT setting_value FROM settings WHERE setting_key=?');
        $select->execute([$key]);
        $value=$select->fetchColumn();
        $record=$value===false?null:auth_remember_record($value);
        $hash=auth_remember_hash($parts[1]);
        if ($record&&(hash_equals($record['hash'],$hash)||hash_equals((string)($record['previous_hash']??''),$hash))) {
            $delete=db()->prepare('DELETE FROM settings WHERE setting_key=?');
            $delete->execute([$key]);
        }
    }
    unset($_SESSION['remember_selector']);
    auth_remember_cookie('',time()-3600);
}
function auth_remember_user(array $user): void {
    $pdo=db(); $expires=time()+AUTH_REMEMBER_SECONDS;
    $cleanup=$pdo->prepare("DELETE FROM settings WHERE setting_key LIKE 'auth:remember:%' AND CAST(SUBSTRING_INDEX(setting_value,':',1) AS UNSIGNED)<=?");
    $cleanup->execute([time()]);
    $selector=bin2hex(random_bytes(16)); $validator=bin2hex(random_bytes(32));
    $record=['user_id'=>(int)$user['id'],'hash'=>auth_remember_hash($validator),'password'=>hash('sha256',$user['password_hash'])];
    $insert=$pdo->prepare('INSERT INTO settings (setting_key,setting_value) VALUES (?,?)');
    $insert->execute(['auth:remember:'.$selector,$expires.':'.json_encode($record,JSON_THROW_ON_ERROR)]);
    $_SESSION['remember_selector']=$selector;
    auth_remember_cookie($selector.':'.$validator,$expires);
}
function auth_restore_remembered(): void {
    if (!empty($_SESSION['user_id'])||!isset($_COOKIE[AUTH_REMEMBER_COOKIE])) return;
    $parts=auth_remember_parts();
    if (!$parts) { auth_remember_cookie('',time()-3600); return; }
    [$selector,$validator]=$parts; $key='auth:remember:'.$selector; $pdo=db(); $now=time();
    $pdo->beginTransaction();
    try {
        // Serialize token rotation; concurrent requests may use the old validator briefly.
        $select=$pdo->prepare('SELECT setting_value FROM settings WHERE setting_key=? FOR UPDATE');
        $select->execute([$key]); $value=$select->fetchColumn();
        $record=$value===false?null:auth_remember_record($value);
        $hash=auth_remember_hash($validator);
        $current=$record&&hash_equals($record['hash'],$hash);
        $previous=$record&&($record['previous_until']??0)>$now&&hash_equals((string)($record['previous_hash']??''),$hash);
        $user=null;
        if ($record&&$record['expires']>$now&&($current||$previous)) {
            $select=$pdo->prepare('SELECT id,password_hash FROM users WHERE id=?');
            $select->execute([$record['user_id']]); $user=$select->fetch();
            if ($user&&!hash_equals($record['password'],hash('sha256',$user['password_hash']))) $user=null;
        }
        $newValidator=null;
        if ($user&&$current) {
            $newValidator=bin2hex(random_bytes(32));
            $record['previous_hash']=$record['hash']; $record['previous_until']=$now+AUTH_REMEMBER_GRACE;
            $record['hash']=auth_remember_hash($newValidator);
            $update=$pdo->prepare('UPDATE settings SET setting_value=? WHERE setting_key=?');
            $update->execute([$record['expires'].':'.json_encode($record,JSON_THROW_ON_ERROR),$key]);
        } elseif (!$user&&$record&&($record['expires']<=$now||$current||$previous)) {
            $delete=$pdo->prepare('DELETE FROM settings WHERE setting_key=?'); $delete->execute([$key]);
        }
        $pdo->commit();
        if (!$user) { auth_remember_cookie('',time()-3600); return; }
        auth_sign_in((int)$user['id']);
        $_SESSION['remember_selector']=$selector;
        if ($newValidator!==null) auth_remember_cookie($selector.':'.$newValidator,$record['expires']);
    } catch (Throwable $error) {
        if ($pdo->inTransaction()) $pdo->rollBack();
        throw $error;
    }
}

function auth_session_check(): void {
    if (empty($_SESSION['user_id'])) return;
    $now=time();
    if (($_SESSION['app_context']??null)!==AUTH_APP_CONTEXT ||
        !isset($_SESSION['authenticated_at'],$_SESSION['last_activity']) ||
        $now-(int)$_SESSION['last_activity']>=AUTH_IDLE_SECONDS ||
        $now-(int)$_SESSION['authenticated_at']>=AUTH_MAX_SECONDS) {
        $_SESSION=[];
        session_regenerate_id(true);
        flash('Sessione scaduta. Accedi nuovamente.','error');
        return;
    }
    $user=db()->prepare('SELECT password_hash FROM users WHERE id=?');
    $user->execute([(int)$_SESSION['user_id']]);
    $passwordHash=$user->fetchColumn();
    if (!is_string($passwordHash)||!is_string($_SESSION['password_fingerprint']??null)||
        !hash_equals($_SESSION['password_fingerprint'],hash('sha256',$passwordHash))) {
        $_SESSION=[];
        session_regenerate_id(true);
        flash('La password è stata aggiornata. Accedi nuovamente.','error');
        return;
    }
    if ($now-(int)($_SESSION['rotated_at']??0)>=AUTH_ROTATE_SECONDS) {
        session_regenerate_id(true);
        $_SESSION['rotated_at']=$now;
    }
    $_SESSION['last_activity']=$now;
}
function auth_sign_in(int $userId): void {
    $query=db()->prepare('SELECT password_hash FROM users WHERE id=?');
    $query->execute([$userId]);
    $passwordHash=$query->fetchColumn();
    if (!is_string($passwordHash)) throw new RuntimeException('Account amministratore non disponibile.');
    session_regenerate_id(true);
    $_SESSION=['app_context'=>AUTH_APP_CONTEXT,'user_id'=>$userId,'password_fingerprint'=>hash('sha256',$passwordHash),'authenticated_at'=>time(),'last_activity'=>time(),'rotated_at'=>time()];
}
function auth_sign_out(): void {
    auth_forget_remembered();
    $_SESSION=[];
    if (ini_get('session.use_cookies')) {
        $cookie=session_get_cookie_params();
        setcookie(session_name(),'', ['expires'=>time()-3600,'path'=>$cookie['path'],'secure'=>$cookie['secure'],'httponly'=>true,'samesite'=>'Lax']);
    }
    session_destroy();
}
function auth_rate_key(): string {
    // Only trust the address supplied by the server, never client forwarding headers.
    return 'auth:ip:'.hash('sha256',(string)($_SERVER['REMOTE_ADDR']??'unknown'));
}
function auth_reserve_attempt(): void {
    $pdo=db(); $now=time(); $key=auth_rate_key();
    // Private namespace in the existing settings table: no schema migration needed.
    // Expiry:counter values contain no raw IPs, email addresses or passwords.
    $cleanup=$pdo->prepare("DELETE FROM settings WHERE setting_key LIKE 'auth:ip:%' AND CAST(SUBSTRING_INDEX(setting_value,':',1) AS UNSIGNED)<=?");
    $cleanup->execute([$now]);
    $pdo->beginTransaction();
    try {
        $insert=$pdo->prepare('INSERT INTO settings (setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_key=VALUES(setting_key)');
        $insert->execute([$key,($now+AUTH_LOGIN_WINDOW).':0']);
        $select=$pdo->prepare('SELECT setting_value FROM settings WHERE setting_key=? FOR UPDATE');
        $select->execute([$key]);
        [$expires,$count]=array_map('intval',explode(':',(string)$select->fetchColumn(),2));
        if ($count>=AUTH_LOGIN_LIMIT) throw new InvalidArgumentException('Troppi tentativi. Riprova tra 15 minuti.');
        $update=$pdo->prepare('UPDATE settings SET setting_value=? WHERE setting_key=?');
        $update->execute([$expires.':'.($count+1),$key]);
        $pdo->commit();
    } catch (Throwable $error) {
        if ($pdo->inTransaction()) $pdo->rollBack();
        throw $error;
    }
}
function auth_clear_attempts(): void {
    $delete=db()->prepare('DELETE FROM settings WHERE setting_key=?');
    $delete->execute([auth_rate_key()]);
}
