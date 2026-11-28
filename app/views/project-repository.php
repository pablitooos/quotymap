<?php
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
$repositoryConfig=config()['gitea']??[];
$configured=trim((string)($repositoryConfig['base_url']??''))!=='' && trim((string)($repositoryConfig['token']??''))!=='';
$roadmapPath=$repository['roadmap_path']??'';
$automaticPath=$roadmapPath==='';
?>
<div class="project-git">
<?php if($repository): ?>
<div class="repository-summary">
<p><strong>Git · <?=e($repository['owner'].'/'.$repository['repo'])?></strong> <span class="badge <?=$repository['enabled']?'active':'paused'?>"><?=$repository['enabled']?'Collegato':'Sincronizzazione sospesa'?></span></p>
<p class="muted">Ultimo controllo: <?=e($repository['last_checked_at']??'mai')?></p>
<?php if(!empty($repository['last_error'])): ?><p class="repository-error" role="status"><?=e($repository['last_error'])?> I task mostrano l’ultima importazione riuscita.</p><?php elseif(!$repository['last_synced_at']): ?><p class="muted">In attesa della prima sincronizzazione.</p><?php endif; ?>
<form method="post" action="<?=e(url())?>" class="repository-sync" data-repository-sync>
<?=csrf_field()?><input type="hidden" name="action" value="sync_repository"><input type="hidden" name="id" value="<?=e($project['id'])?>">
<button class="button secondary" type="submit" <?=!$configured||!$repository['enabled']?'disabled':''?>>Sincronizza Git</button>
</form>
<?php if(!$configured): ?><p class="muted">Configura la connessione Gitea sul server per sincronizzare.</p><?php elseif(!$repository['enabled']): ?><p class="muted">Riattiva la sincronizzazione dall’ingranaggio.</p><?php endif; ?>
</div>
<?php else: ?>
<div class="repository-summary"><p><strong>Roadmap Git</strong></p><p class="muted">Collega un repository dall’ingranaggio.</p></div>
<?php endif; ?>
<details class="repository-settings">
<summary class="icon-button" aria-label="<?=$repository?'Gestisci collegamento Git':'Collega repository Git'?>" title="<?=$repository?'Gestisci collegamento Git':'Collega repository Git'?>"><svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m9 3-.7 2.2-2 .9-2.1-.5-2 3.4 1.5 1.7v2.6L2.2 15l2 3.4 2.1-.5 2 .9L9 21h4l.7-2.2 2-.9 2.1.5 2-3.4-1.5-1.7v-2.6L19.8 9l-2-3.4-2.1.5-2-.9L13 3Z"/><circle cx="11" cy="12" r="3"/></svg></summary>
<h3><?=$repository?'Collegamento Git':'Collega repository Git'?></h3>
<?php if(!$configured): ?><p class="muted">Connessione Gitea da configurare sul server. Puoi già associare il repository al progetto.</p><?php endif; ?>
<?php start_form('save_repository',$project['id']); ?>
<?php if($configured): ?>
<div class="repository-picker" data-repository-picker data-endpoint="<?=e(url('gitea-repositories'))?>" hidden>
<label class="field"><span>Filtra repository</span><input type="search" data-repository-filter placeholder="Cerca per nome o proprietario" autocomplete="off"></label>
<label class="field"><span>Repository Gitea</span><select data-repository-select><option value="" disabled selected>Scegli un repository</option></select></label>
<div class="actions"><button class="button secondary" type="button" data-repository-load>Carica repository</button><button class="button secondary" type="button" data-repository-more hidden>Carica altri</button></div>
<p class="muted" data-repository-status role="status" aria-live="polite"></p>
</div>
<?php endif; ?>
<details class="repository-manual" data-repository-manual <?=!$configured?'open':''?>>
<summary>Inserimento manuale</summary>
<div class="form-grid">
<?php field('owner','Proprietario / organizzazione',$repository['owner']??'','text',true); field('repo','Repository',$repository['repo']??'','text',true); ?>
</div>
</details>
<div class="form-grid">
<?php field('branch','Branch (vuoto = predefinito)',$repository['branch']??''); ?>
<div class="roadmap-path-field">
<span class="field-label">Roadmap</span>
<div class="roadmap-path-row">
<details class="roadmap-path-picker" data-roadmap-path-picker>
<summary data-roadmap-path-toggle aria-label="Configura ricerca roadmap" title="Configura ricerca roadmap"><span class="roadmap-path-summary" data-roadmap-path-summary><?=e($automaticPath?'Automatico: docs/roadmap.md → ROADMAP.md':$roadmapPath)?></span><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m9 3-.7 2.2-2 .9-2.1-.5-2 3.4 1.5 1.7v2.6L2.2 15l2 3.4 2.1-.5 2 .9L9 21h4l.7-2.2 2-.9 2.1.5 2-3.4-1.5-1.7v-2.6L19.8 9l-2-3.4-2.1.5-2-.9L13 3Z"/><circle cx="11" cy="12" r="3"/></svg></summary>
<fieldset class="roadmap-path-options"><legend>Ricerca roadmap</legend>
<label><input type="radio" name="roadmap_mode" value="auto" <?=$automaticPath?'checked':''?>> Automatica</label>
<p class="muted">Prima docs/roadmap.md, poi ROADMAP.md nella radice.</p>
<label><input type="radio" name="roadmap_mode" value="custom" <?=!$automaticPath?'checked':''?>> Percorso personalizzato</label>
<div data-roadmap-path-custom><?php field('roadmap_path','Percorso roadmap',$roadmapPath); ?></div>
</fieldset>
</details>
</div>
</div>
<label class="repository-enabled full"><input type="checkbox" name="enabled" value="1" <?=!$repository||$repository['enabled']?'checked':''?>> Sincronizzazione attiva</label>
</div>
<p class="muted">Titoli e stati dei task Git si aggiornano dalla roadmap. I task manuali restano indipendenti.</p>
<button class="button secondary">Salva collegamento Git</button>
</form>
<?php if($repository): ?>
<p class="muted">Ultima importazione: <?=e($repository['last_synced_at']??'mai')?>. Puoi cambiare percorso conservando gli ID dei task. Per cambiare repository o branch, scollega prima: i task importati diventeranno manuali.</p>
<form method="post" action="<?=e(url())?>" data-confirm="Scollegare il repository? I task importati saranno conservati come task manuali, inclusi quelli assenti dalla roadmap.">
<?=csrf_field()?><input type="hidden" name="action" value="disconnect_repository"><input type="hidden" name="id" value="<?=e($project['id'])?>"><button class="button danger">Scollega repository</button>
</form>
<?php endif; ?>
</details>
</div>
