<?php
declare(strict_types=1);
define('STUDIO_APP',true);
date_default_timezone_set('Europe/Rome');
require __DIR__.'/app/bootstrap.php';
if (in_array($_GET['page']??null,['manifest','sw'],true)) { require __DIR__.'/app/pwa.php'; $_GET['page']==='sw' ? pwa_service_worker() : pwa_manifest(); }
try { $pdo=db(); $hasAdmin=(bool)$pdo->query('SELECT COUNT(*) FROM users')->fetchColumn(); if ($hasAdmin) auth_restore_remembered(); }
catch(Throwable $error) { http_response_code(503); ?><!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Configura Studio</title><link rel="icon" type="image/webp" href="assets/favicon.webp"><link rel="stylesheet" href="assets/app.css?v=<?=filemtime(__DIR__.'/assets/app.css')?>"><body class="auth-shell"><main class="auth-card"><span class="eyebrow">STUDIO · PRIMO AVVIO</span><h1>Prepariamo il tuo spazio.</h1><p>Configura MariaDB per iniziare a lavorare con clienti, preventivi e progetti.</p><ol><li>Crea un database <strong>preventivi</strong> e un utente dedicato in phpMyAdmin.</li><li>Importa <code>database/schema.sql</code> nel database.</li><li>Copia <code>config/example.php</code> in <code>config/local.php</code> e inserisci le credenziali. Il percorso locale è <code>/preventivi</code>.</li><li>Ricarica questa pagina e crea il tuo account amministratore.</li></ol><p class="muted">Guida completa: docs/DEPLOY.md nella cartella del progetto.</p><a class="button" href="index.php">Verifica configurazione</a></main></body></html><?php exit; }
if (($_GET['page']??null)==='gitea-repositories') {
    require __DIR__.'/app/repository-picker.php';
    roadmap_repository_picker_response();
}
if (($_GET['page']??null)==='gitea-sync') {
    require __DIR__.'/app/repository-sync.php';
    roadmap_repository_sync_response();
}
require __DIR__.'/app/actions.php';
$page=is_string($_GET['page']??null)?$_GET['page']:'dashboard';
if (!empty($_SESSION['user_id'])&&in_array($page,['login','setup'],true)) redirect();
if (!$hasAdmin) $page='setup'; elseif (empty($_SESSION['user_id'])) $page='login';
if ($page==='logo') logo_response();
if (($_GET['page']??'')==='notification-count') {
    header('Content-Type: application/json; charset=utf-8');
    if (empty($_SESSION['user_id'])) { http_response_code(401); echo '{}'; exit; }
    try { $nc=notification_config(); echo json_encode(['count'=>$nc['in_app']?count(notification_unread(notification_deadlines($nc))):0],JSON_THROW_ON_ERROR); }
    catch (Throwable $error) { http_response_code(503); echo '{}'; }
    exit;
}

function rows(string $sql,array $params=[]): array { $s=db()->prepare($sql);$s->execute($params);return $s->fetchAll(); }
function one(string $table,int $id): array { return rows("SELECT * FROM $table WHERE id=?",[$id])[0]??[]; }
function field(string $name,string $label,mixed $value='',string $type='text',bool $required=false): void {
    if ($type==='text' && in_array($name,['phone','business_phone'],true)) $type='tel';
    if ($type==='text' && $name==='business_email') $type='email';
    $auth=in_array($GLOBALS['page']??'',['login','setup'],true);
    $autocomplete=match($name){'password'=>($GLOBALS['page']??'')==='setup'?'new-password':'current-password','current_password'=>'current-password','new_password','confirm_password'=>'new-password',default=>($type==='email'?($auth?'username':'email'):($type==='tel'?'tel':''))};
    ?><label class="field"><span><?=e($label)?></span><input type="<?=e($type)?>" name="<?=e($name)?>" value="<?=e($value)?>" <?=$autocomplete!==''?'autocomplete="'.e($autocomplete).'"':''?> <?=$required?'required':''?> <?=$type==='number'?($name==='tax_rate'?'step="0.01" min="0" max="100"':'step="any"'):''?>></label><?php }
function area(string $name,string $label,mixed $value=''): void { ?><label class="field full"><span><?=e($label)?></span><textarea name="<?=e($name)?>" rows="3"><?=e($value)?></textarea></label><?php }
function select_field(string $name,string $label,array $options,mixed $value='',bool $required=false): void { ?><label class="field"><span><?=e($label)?></span><select name="<?=e($name)?>" <?=$required?'required':''?>><?php foreach($options as $k=>$v):?><option value="<?=e($k)?>" <?=(string)$value===(string)$k?'selected':''?>><?=e($v)?></option><?php endforeach?></select></label><?php }
function start_form(string $action,mixed $id=0): void { ?><form method="post" action="<?=e(url())?>"><?=csrf_field()?><input type="hidden" name="action" value="<?=e($action)?>"><input type="hidden" name="id" value="<?=e($id)?>"><?php }
function delete_form(string $action,int $id,string $label='Elimina'): void { ?><form method="post" action="<?=e(url())?>" data-confirm="Confermi l’eliminazione? Questa operazione è definitiva."><?=csrf_field()?><input type="hidden" name="action" value="<?=e($action)?>"><input type="hidden" name="id" value="<?=$id?>"><button class="button danger" type="submit"><?=e($label)?></button></form><?php }
function ui_icon(string $name,string $class=''): string {
    $paths=[
        'sparkles'=>'m12 3 2.6 6.4L21 12l-6.4 2.6L12 21l-2.6-6.4L3 12l6.4-2.6Z M20 2v4 M18 4h4',
        'compass'=>'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M16 8l-2 6-6 2 2-6Z',
        'layers'=>'m12 3 10 5-10 5L2 8Z M2 12l10 5 10-5 M2 16l10 5 10-5',
        'rocket'=>'M14 5c3-3 7-3 7-3s0 4-3 7l-7 7-5-5Z M6 11H2l4-5 5-1 M11 16v4l5-4 1-5 M7 17l-4 4 M3 17l-1 3 3-1 M16 6h.01',
        'leaf'=>'M20 3C11 2 3 6 4 13a6 6 0 0 0 10 5c4-3 6-8 6-15Z M3 22l12-12',
        'orbit'=>'M12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M4 4c4-4 20 12 16 16S0 8 4 4Z M20 4C16 0 0 16 4 20S24 8 20 4Z',
        'check'=>'m5 12 4 4L19 6',
        'target'=>'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 17a5 5 0 1 0 0-10 5 5 0 0 0 0 10 M12 12h.01',
        'users'=>'M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8',
        'quote'=>'M14 2H5v20h14V7Z M14 2v5h5 M8 12h8 M8 16h6',
        'bell'=>'M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9 M10 21h4',
        'tasks'=>'M9 5h12 M9 12h12 M9 19h12 M2 5l1 1 2-2 M2 12l1 1 2-2 M2 19l1 1 2-2',
    ];
    $path=$paths[$name]??$paths['sparkles'];
    return '<svg class="ui-icon '.e($class).'" aria-hidden="true" focusable="false" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'.e($path).'"/></svg>';
}
function ui_motion_scene(string $symbol='quote'): void { ?>
<span class="motion-scene no-print" aria-hidden="true"><span class="motion-stage">
<span class="motion-orbit"></span><span class="motion-sphere"></span>
<span class="motion-document motion-document-back"></span>
<span class="motion-document motion-document-front"><span class="motion-document-icon"><?=ui_icon($symbol)?></span><span class="motion-line"></span><span class="motion-line"></span><span class="motion-line"></span><span class="motion-chart"><i></i><i></i><i></i><i></i></span></span>
<span class="motion-check"><?=ui_icon('check')?></span><span class="motion-dot"></span>
</span></span>
<?php }
function list_toolbar(string $target,string $label,array $states=[]): void { ?>
<form class="list-toolbar no-print" role="search" data-list-toolbar data-list-target="<?=e($target)?>" hidden>
<label class="list-search"><span class="sr-only"><?=e($label)?></span><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/></svg><input type="search" data-list-search placeholder="<?=e($label)?>" autocomplete="off" aria-controls="<?=e($target)?>"></label>
<?php if($states): ?><label class="list-state"><span class="sr-only">Filtra per stato</span><select data-list-filter aria-controls="<?=e($target)?>"><option value="">Tutti gli stati</option><?php foreach($states as $value=>$title): ?><option value="<?=e($value)?>"><?=e($title)?></option><?php endforeach; ?></select></label><?php endif; ?>
<span class="list-count muted" data-list-count role="status" aria-live="polite" aria-atomic="true"></span><button class="button secondary" type="reset" data-list-reset hidden>Azzera filtri</button>
</form><p class="card empty list-no-results" data-list-empty="<?=e($target)?>" hidden>Nessun risultato. Prova un altro nome o azzera i filtri.</p>
<?php }
$quoteStates=['draft'=>'Bozza','sent'=>'Inviato','accepted'=>'Accettato','rejected'=>'Rifiutato'];$projectStates=['active'=>'In corso','paused'=>'In pausa','completed'=>'Completato'];
$flash=$_SESSION['flash']??null;unset($_SESSION['flash']);
$pageLabels=['dashboard'=>'Panoramica','clients'=>'Clienti','quotes'=>'Preventivi','projects'=>'Progetti','notifications'=>'Notifiche','settings'=>'Impostazioni','quote'=>'Dettaglio preventivo','quote-items'=>'Voci preventivo','login'=>'Accedi','setup'=>'Benvenuto'];
?><!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><meta name="theme-color" content="#152b3e"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Studio"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><title><?=e($pageLabels[$page]??'Pagina')?> · Studio</title><link rel="manifest" href="<?=e(url('manifest'))?>" data-sw="<?=e(url('sw'))?>"><link rel="apple-touch-icon" href="assets/apple-touch-icon.png"><link rel="icon" type="image/webp" href="assets/favicon.webp"><link rel="stylesheet" href="assets/app.css?v=<?=filemtime(__DIR__.'/assets/app.css')?>"><script src="assets/app.js?v=<?=filemtime(__DIR__.'/assets/app.js')?>" defer></script></head><body class="<?=in_array($page,['login','setup'])?'auth-shell':''?>">
<?php if(in_array($page,['login','setup'])): ?><main class="auth-card"><?php ui_motion_scene('layers'); ?><span class="eyebrow">IL TUO SPAZIO DI LAVORO</span><h1><?=$page==='setup'?'Benvenuto in Studio.':'Bentornato.'?></h1><p class="muted"><?=$page==='setup'?'Crea il tuo unico account amministratore.':'Accedi per dare forma ai tuoi prossimi progetti.'?></p><?php if($flash):?><p role="alert" class="alert"><?=e($flash['message'])?></p><?php endif?><?php start_form($page==='setup'?'setup_admin':'login');?><div class="form-grid"><?php if($page==='setup') field('name','Il tuo nome','','text',true);field('email','Email','','email',true);field('password','Password'.($page==='setup'?' · almeno 12 caratteri':''),'','password',true);?></div><?php if($page==='login'): ?><label class="remember-login"><input type="checkbox" name="remember" value="1"> <span>Ricordami per 30 giorni</span></label><?php endif; ?><button class="button" type="submit"><?=$page==='setup'?'Crea il tuo spazio':'Accedi'?></button></form></main>
<?php else: require_login(); $titles=['dashboard'=>'Panoramica','clients'=>'Clienti','quotes'=>'Preventivi','projects'=>'Progetti','notifications'=>'Notifiche','settings'=>'Impostazioni','quote'=>'Dettaglio preventivo','quote-items'=>'Voci preventivo']; if(!isset($titles[$page])) {http_response_code(404);$page='notfound';} ?>
<a class="skip-link no-print" href="#main-content">Vai al contenuto</a><div class="layout"><aside class="sidebar no-print"><a class="brand" href="<?=e(url())?>" aria-label="Panoramica"><?php $sidebarLogo=logo_available_filename();if($sidebarLogo!==''): ?><img class="sidebar-logo" data-logo-image src="<?=e(url('logo',['v'=>$sidebarLogo]))?>" alt="<?=e(setting('business_name')?:'Logo aziendale')?>"><?php endif; ?><span class="brand-fallback" data-brand-fallback <?=$sidebarLogo!==''?'hidden':''?>><?=ui_icon('layers','brand-mark')?><span><?=e(setting('business_name')?:'Preventivi')?><small>Il tuo lavoro, in ordine.</small></span></span></a><div class="eyebrow">WORKSPACE</div><nav class="nav" aria-label="Sezioni principali"><?php foreach(['dashboard'=>['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','Panoramica'],'clients'=>['M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8','Clienti'],'quotes'=>['M14 2H5v20h14V7Z M14 2v5h5 M8 12h8 M8 16h6','Preventivi'],'projects'=>['M3 7V4h7l2 3h9v14H3Z M3 11h18','Progetti'],'settings'=>['m9 3-.7 2.2-2 .9-2.1-.5-2 3.4 1.5 1.7v2.6L2.2 15l2 3.4 2.1-.5 2 .9L9 21h4l.7-2.2 2-.9 2.1.5 2-3.4-1.5-1.7v-2.6L19.8 9l-2-3.4-2.1.5-2-.9L13 3Z M14 12a3 3 0 1 0-6 0 3 3 0 0 0 6 0','Impostazioni']] as $key=>$nav):?><a class="<?=$page===$key||(in_array($page,['quote','quote-items'],true)&&$key==='quotes')?'active':''?>" href="<?=e(url($key))?>" <?=($page===$key||(in_array($page,['quote','quote-items'],true)&&$key==='quotes'))?'aria-current="page"':''?>><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="<?=e($nav[0])?>"/></svg><?=$nav[1]?></a><?php endforeach?></nav><div class="sidebar-footer sidebar-bottom"><small>SPAZIO PERSONALE</small><p>Un posto per ogni idea.<br>Un passo per ogni progetto.</p><?php start_form('logout');?><button class="button secondary" type="submit">Esci dall’account</button></form></div></aside><main class="main" id="main-content" tabindex="-1"><header class="topbar no-print"><span>Workspace personale <span class="muted">/ <?=e($titles[$page]??'Pagina')?></span></span><button class="button secondary pwa-install" type="button" data-pwa-install hidden>Installa app</button><a class="button secondary notification-link" href="<?=e(url('notifications'))?>" data-notification-count data-notification-endpoint="<?=e(url('notification-count'))?>" aria-live="polite" aria-label="Notifiche (<?=$notificationCount=notification_config()['in_app']?count(notification_unread(notification_deadlines())):0?>)" title="Notifiche"><?=ui_icon('bell')?><span class="notification-badge" data-notification-badge aria-hidden="true" <?=$notificationCount===0?'hidden':''?>><?=$notificationCount?></span></a><span><?=date('d.m.Y')?></span></header><p class="connection-status no-print" data-connection-status role="status" aria-live="polite" hidden></p><?php if($flash):?><div class="alert <?=e($flash['type'])?>" role="status"><?=e($flash['message'])?></div><?php endif?>
<?php $pageView=match($page){'dashboard'=>'dashboard.php','clients'=>'clients.php','quotes'=>'quotes.php','quote'=>'quote.php','quote-items'=>'quote-items.php','projects'=>'projects.php','notifications'=>'notifications.php','settings'=>'settings.php',default=>'not-found.php'}; require __DIR__.'/app/views/pages/'.$pageView; ?>
</main></div><?php endif?></body></html>
