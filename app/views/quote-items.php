<?php
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
$editKey=is_string($_GET['edit']??null)?$_GET['edit']:'';
$entries=db()->query("SELECT setting_key,setting_value FROM settings WHERE setting_key LIKE 'qdesc:%' ORDER BY setting_value")->fetchAll(PDO::FETCH_KEY_PAIR);
$editing=$editKey!==''&&array_key_exists($editKey,$entries);
?>
<div class="page-header"><div><span class="eyebrow">LE TUE DESCRIZIONI</span><h1>Voci preventivo</h1><p class="muted">Gestisci le descrizioni da richiamare nei prossimi preventivi.</p></div><?php ui_motion_scene('quote'); ?><a class="button secondary" href="<?=e(url('quotes'))?>">Torna ai preventivi</a></div>
<section class="card"><h2><?=$editing?'Modifica voce':'Aggiungi una voce'?></h2><p class="muted">Le modifiche riguardano i suggerimenti. Per cambiare una riga già inserita, apri il relativo preventivo e scegli Modifica.</p>
<?php start_form('save_description'); ?><input type="hidden" name="history_key" value="<?=e($editing?$editKey:'')?>"><div class="form-grid"><label class="field full"><span>Descrizione della voce</span><input name="description" value="<?=e($editing?$entries[$editKey]:'')?>" maxlength="10000" required></label></div><div class="actions history-form-actions"><button class="button"><?=$editing?'Salva voce':'Aggiungi voce'?></button><?php if($editing): ?><a class="button secondary" href="<?=e(url('quote-items'))?>">Annulla</a><?php endif; ?></div></form></section>
<section class="card"><div class="section-heading"><h2>Voci salvate</h2><span class="muted"><?=count($entries)?> voci</span></div>
<?php if(!$entries): ?><p class="empty">Nessuna voce salvata. Aggiungine una o salva il tuo primo preventivo.</p><?php endif; ?>
<?php foreach($entries as $key=>$description): ?><div class="description-entry"><div><?=e($description)?></div><div class="actions"><a class="button secondary" href="<?=e(url('quote-items',['edit'=>$key]))?>">Modifica</a><form method="post" action="<?=e(url())?>" data-confirm="Rimuovere questa voce dai suggerimenti? I preventivi già compilati restano invariati."><?=csrf_field()?><input type="hidden" name="action" value="delete_description"><input type="hidden" name="history_key" value="<?=e($key)?>"><button class="button danger">Rimuovi</button></form></div></div><?php endforeach; ?>
</section>
