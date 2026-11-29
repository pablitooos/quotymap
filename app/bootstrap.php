<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
ini_set('display_errors','0');
ini_set('log_errors','1');
$https = !empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off';
if (session_status() === PHP_SESSION_NONE) {
    ini_set('session.use_strict_mode','1');
    ini_set('session.use_only_cookies','1');
    ini_set('session.gc_maxlifetime','28800');
    session_name('preventivi_session');
    session_set_cookie_params(['httponly'=>true,'secure'=>$https,'samesite'=>'Lax','path'=>rtrim(dirname($_SERVER['SCRIPT_NAME'] ?? '/index.php'),'/') . '/']);
    if (PHP_SAPI !== 'cli') session_start();
}
if (PHP_SAPI !== 'cli') {
header('X-Content-Type-Options: nosniff');
header('X-Frame-Options: DENY');
header('Cache-Control: no-store, private');
header("Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'");
header('Referrer-Policy: same-origin');
}
function config(): array {
    static $config;
    if ($config !== null) return $config;
    $file=dirname(__DIR__).'/config/local.php';
    if (!is_file($file)) throw new RuntimeException('Configurazione assente: copia config/example.php in config/local.php e inserisci le credenziali MariaDB.');
    $config=require $file;
    if (!is_array($config)) throw new RuntimeException('Configurazione non valida.');
    return $config;
}
function db(): PDO {
    static $pdo;
    if ($pdo) return $pdo;
    $c=config()['db'];
    $pdo=new PDO('mysql:host='.$c['host'].';port='.($c['port']??3306).';dbname='.$c['name'].';charset=utf8mb4',$c['user'],$c['password'],[PDO::ATTR_ERRMODE=>PDO::ERRMODE_EXCEPTION,PDO::ATTR_DEFAULT_FETCH_MODE=>PDO::FETCH_ASSOC,PDO::ATTR_EMULATE_PREPARES=>false]);
    return $pdo;
}
function e(mixed $value): string { return htmlspecialchars((string)($value??''),ENT_QUOTES|ENT_SUBSTITUTE,'UTF-8'); }
function url(string $route='dashboard',array $params=[]): string { $base=rtrim((string)(config()['app']['base_path']??''),'/'); return $base.'/index.php?'.http_build_query(['page'=>$route]+$params); }
function csrf_field(): string { $_SESSION['csrf']??=bin2hex(random_bytes(32)); return '<input type="hidden" name="csrf" value="'.e($_SESSION['csrf']).'">'; }
function money(mixed $amount): string { return number_format((float)$amount,2,',','.').' €'; }
function setting(string $key,string $fallback=''): string { static $settings; if ($settings===null) $settings=db()->query("SELECT setting_key,setting_value FROM settings WHERE setting_key NOT LIKE 'auth:%' AND setting_key NOT LIKE 'qdesc:%' AND setting_key NOT LIKE 'qhide:%' AND setting_key NOT LIKE 'notify:%'")->fetchAll(PDO::FETCH_KEY_PAIR); return (string)($settings[$key]??$fallback); }
function require_login(): void { if (empty($_SESSION['user_id'])) { header('Location: '.url('login')); exit; } }
function redirect(string $route='dashboard',array $params=[]): never { header('Location: '.url($route,$params)); exit; }
function flash(string $message,string $type='success'): void { $_SESSION['flash']=['message'=>$message,'type'=>$type]; }

require __DIR__.'/auth.php';
auth_session_check();

require __DIR__.'/projects.php';
require __DIR__.'/roadmaps.php';
require __DIR__.'/logo.php';

require __DIR__.'/quote-history.php';

require __DIR__.'/notifications.php';
