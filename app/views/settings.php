<?php if (!defined('STUDIO_APP')) { http_response_code(404); exit; } ?>
<div class="page-header"><div><span class="eyebrow">LA TUA IDENTITÀ</span><h1>Impostazioni</h1><p class="muted">I dati e il logo che compariranno sui tuoi preventivi.</p></div><?php ui_motion_scene('compass'); ?></div>
<section class="card">
<h2>Dati dell’attività</h2><p class="muted">Intestazione e contatti per le tue proposte.</p>
<form method="post" action="<?=e(url())?>"><?=csrf_field()?>
<input type="hidden" name="action" value="save_settings">
<div class="form-grid">
<?php foreach(['business_name'=>'Nome attività','business_email'=>'Email','business_phone'=>'Telefono','business_vat'=>'Partita IVA / codice fiscale'] as $key=>$label) field($key,$label,setting($key));area('business_address','Indirizzo',setting('business_address'));area('quote_footer','Testo a piè di pagina',setting('quote_footer')); ?>
</div><button class="button">Salva impostazioni</button></form></section>
<section class="card"><h2>Sicurezza accesso</h2><p class="muted">Aggiorna la password amministratore. Le altre sessioni verranno richieste di nuovo al prossimo accesso.</p>
<form method="post" action="<?=e(url())?>"><?=csrf_field()?>
<input type="hidden" name="action" value="change_password">
<div class="form-grid">
<?php field('current_password','Password attuale','','password',true);field('new_password','Nuova password · almeno 12 caratteri','','password',true);field('confirm_password','Conferma nuova password','','password',true); ?>
</div><button class="button">Aggiorna password</button></form></section>
<section class="card"><h2>Logo aziendale</h2>
<?php $storedLogo=logo_filename();$logo=logo_available_filename(); ?>
<p class="alert error" role="status" data-logo-warning <?=$storedLogo!=='' && $logo===''?'':'hidden'?>>Il logo salvato non è disponibile. Caricalo di nuovo per ripristinarlo nella sidebar e nei preventivi.</p>
<form method="post" action="<?=e(url())?>" enctype="multipart/form-data"><?=csrf_field()?>
<input type="hidden" name="action" value="upload_logo">
<label class="field full"><span>File del logo</span><input type="file" name="business_logo" accept="image/png,image/jpeg,image/webp" aria-describedby="logo-help" required><small id="logo-help">PNG, JPEG o WebP, massimo 2 MB. Manteniamo le proporzioni e la trasparenza. Il logo compare nell’anteprima e nel PDF.</small></label>
<button class="button">Carica logo</button></form>
<?php if($logo!==''): ?>
<div class="logo-preview"><h2>Logo attuale</h2><img class="business-logo" data-logo-image src="<?=e(url('logo',['v'=>$logo]))?>" alt="Logo aziendale"><?php start_form('remove_logo'); ?><button class="button danger" type="submit">Rimuovi logo</button></form></div>
<?php endif; ?>
</section>
<section class="card"><h2>Notifiche e scadenze</h2>
<p class="muted">Avvisi per preventivi in bozza o inviati, progetti attivi e task aperti. L’anticipo include oggi; gli elementi scaduti o conclusi sono esclusi. Le email sono destinate all’amministratore.</p>
<?php $nc=notification_config(); ?>
<form method="post" action="<?=e(url())?>"><?=csrf_field()?>
<input type="hidden" name="action" value="save_notification_settings">
<div class="form-grid">
<label class="field"><span>Anticipo in giorni</span><input type="number" name="notify_days" min="0" max="30" step="1" value="<?=e($nc['days'])?>" required></label>
<label class="field"><span>Avvisi in app e PWA aperta</span><input type="checkbox" name="notify_in_app" value="1" <?=$nc['in_app']?'checked':''?>></label>
<label class="field"><span>Riepilogo email giornaliero</span><input type="checkbox" name="notify_email" value="1" <?=$nc['email_enabled']?'checked':''?>></label>
<?php field('notify_recipient','Email destinatario',$nc['recipient'],'email');field('smtp_host','Host SMTP',$nc['host']); ?>
<label class="field"><span>Porta SMTP</span><input type="number" name="smtp_port" min="1" max="65535" step="1" value="<?=e($nc['port'])?>" required></label>
<?php select_field('smtp_security','Connessione protetta',['starttls'=>'STARTTLS (solitamente porta 587)','tls'=>'TLS diretto (solitamente porta 465)'],$nc['security']);field('smtp_sender','Email mittente',$nc['sender'],'email');field('smtp_username','Utente SMTP',$nc['username']); ?>
<label class="field"><span>Password SMTP</span><input type="password" name="smtp_password" value="" autocomplete="new-password" maxlength="1000"><small><?=$nc['password']!==''?'Password salvata. Lascia vuoto per conservarla.':'Nessuna password salvata.'?></small></label>
<label class="field"><span>Cancella password SMTP salvata</span><input type="checkbox" name="smtp_clear_password" value="1"></label>
</div><button class="button">Salva notifiche</button></form>
<?php start_form('test_notification_email'); ?><p class="muted">La prova usa i valori già salvati e invia subito una email, anche con riepilogo disabilitato.</p><button class="button secondary">Invia email di prova</button></form>
<p class="muted">Per ricevere email anche ad app chiusa, configura sul server l’esecuzione giornaliera di <code>php scripts/send-notifications.php</code> (vedi docs/DEPLOY.md). In app il conteggio si aggiorna ogni minuto mentre la finestra è visibile e connessa. Non sono previste notifiche push di sistema ad app chiusa.</p>
</section>
