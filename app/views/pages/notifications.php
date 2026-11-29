<?php if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
$nc=notification_config();$items=$nc['in_app']?notification_deadlines($nc):[];
$unread=array_fill_keys(array_column(notification_unread($items),'key'),true);
?>
<div class="page-header"><div><span class="eyebrow">SCADENZE IMMINENTI</span><h1>Notifiche</h1><p class="muted">Da oggi ai prossimi <?=e($nc['days'])?> giorni · Europe/Rome. Segnare come letto non modifica la scadenza né le email.</p><p class="muted">Sono inclusi preventivi aperti, progetti attivi e i loro task non completati con una data propria. Scadenze passate, date successive all’intervallo e task senza data restano nei <a href="<?=e(url('projects'))?>">Progetti</a>. La scadenza del progetto non viene ereditata dai task.</p></div><a class="button secondary" href="<?=e(url('notifications'))?>">Aggiorna</a></div>
<?php if (!$nc['in_app']): ?><p class="card empty">Avvisi in app disabilitati. Puoi attivarli nelle <a href="<?=e(url('settings'))?>">impostazioni</a>.</p>
<?php elseif (!$items): ?><p class="card empty">Nessuna scadenza imminente.</p><?php endif; ?>
<?php foreach ($items as $item): ?>
<section class="card"><p class="muted"><?=e(['quote'=>'Preventivo','project'=>'Progetto','task'=>'Task'][$item['type']])?> · <time datetime="<?=e($item['due_date'])?>"><?=e(date('d/m/Y',strtotime($item['due_date'])))?></time></p>
<h2><a href="<?=e($item['url'])?>"><?=e($item['title'])?></a></h2>
<?php if (isset($unread[$item['key']])): start_form('read_notification'); ?><input type="hidden" name="notification_key" value="<?=e($item['key'])?>"><button class="button secondary">Segna come letto</button></form><?php else: ?><p class="muted">Letta</p><?php endif; ?>
</section><?php endforeach; ?>
