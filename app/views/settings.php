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
