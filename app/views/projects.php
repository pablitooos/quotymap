<?php
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
$edit=isset($_GET['edit'])?one('projects',(int)$_GET['edit']):[];
$addedTask=filter_var($_GET['added_task']??0,FILTER_VALIDATE_INT,['options'=>['min_range'=>1]]) ?: 0;
$taskStates=['todo'=>'Da fare','in_progress'=>'In corso','completed'=>'Completato'];
$roadmapReady=roadmap_schema_ready();
$projectThemes=['teal','blue','violet','amber','rose','cyan'];
$projectSymbols=['compass','layers','sparkles','rocket','leaf','orbit'];
?>
<div class="page-header projects-header"><div><span class="eyebrow">UN PASSO ALLA VOLTA</span><div class="project-page-title"><span class="page-symbol"><?=ui_icon('layers')?></span><h1>Progetti</h1></div><p class="muted">Lavori per i clienti e obiettivi personali, con i tuoi prossimi task.</p></div><?php ui_motion_scene('layers'); ?><div class="actions"><form method="post" action="<?=e(url('gitea-sync'))?>" data-sync-all hidden><?=csrf_field()?><button type="submit" class="button secondary"><?=ui_icon('orbit')?> <span>Sincronizza tutti i Git</span></button></form><a class="button" href="<?=e(url('projects',['new'=>1]))?>">+ Nuovo progetto</a></div></div>
<section class="bulk-sync card no-print" data-bulk-sync hidden aria-labelledby="bulk-sync-title">
<div class="section-heading"><h2 id="bulk-sync-title">Sincronizzazione Git</h2><span class="badge" data-bulk-sync-count></span></div>
<p data-bulk-sync-status role="status" aria-live="polite" aria-atomic="true"></p>
<progress data-bulk-sync-progress value="0" max="1" aria-label="Avanzamento sincronizzazione Git"></progress>
<details data-bulk-sync-details><summary>Esiti per progetto</summary><ul data-bulk-sync-results></ul></details>
<a class="button secondary" href="<?=e(url('projects'))?>" data-bulk-sync-refresh hidden>Visualizza progetti aggiornati</a>
</section>
<?php if (!project_schema_ready()): ?>
<section class="card"><h2>Aggiornamento disponibile</h2><p>La gestione dei progetti personali e degli stati dei task richiede l’aggiornamento del database. Segui il comando indicato nelle istruzioni di aggiornamento del progetto.</p></section>
<?php return; endif; ?>
<?php if (!$roadmapReady): ?><p class="alert">Collegamento Git disponibile dopo l’aggiornamento del database con la migrazione 002. I progetti e i task manuali restano disponibili.</p><?php endif; ?>
<?php if(isset($_GET['new'])||isset($_GET['edit'])):
$clients=[''=>'Personale · nessun cliente']+array_column(rows('SELECT id,name FROM clients ORDER BY name'),'name','id'); ?>
<section class="card"><h2><?=$edit?'Modifica progetto':'Nuovo progetto'?></h2>
<?php start_form('save_project',$edit['id']??0); ?>
<div class="form-grid">
<?php field('name','Nome progetto',$edit['name']??'','text',true);select_field('client_id','Cliente (facoltativo)',$clients,$edit['client_id']??''); ?>
<label class="field"><span>Preventivo collegato (facoltativo)</span><select name="quote_id" data-project-quotes><option value="">Nessun preventivo</option>
<?php foreach(rows('SELECT id,client_id,number,title FROM quotes ORDER BY id DESC') as $quote): ?>
<option value="<?=e($quote['id'])?>" data-client="<?=e($quote['client_id'])?>" <?=(string)($edit['quote_id']??'')===(string)$quote['id']?'selected':''?>><?=e($quote['number'].' · '.$quote['title'])?></option>
<?php endforeach; ?></select></label>
<?php select_field('status','Stato',$projectStates,$edit['status']??'active');field('due_date','Scadenza',$edit['due_date']??'','date');area('description','Note del progetto',$edit['description']??''); ?>
</div><div class="actions"><button class="button">Salva progetto</button><a class="button secondary" href="<?=e(url('projects'))?>">Annulla</a></div></form></section>
<?php endif; ?>
<?php
$todayDate=new DateTimeImmutable('today',new DateTimeZone('Europe/Rome'));
$today=$todayDate->format('Y-m-d');
$weekEnd=$todayDate->modify('+7 days')->format('Y-m-d');
$dueOptions=[''=>'Tutte le scadenze task','urgent'=>'Scaduti o entro 7 giorni','overdue'=>'Task scaduti','today'=>'Task in scadenza oggi','week'=>'Task nei prossimi 7 giorni','undated'=>'Task aperti senza data'];
$taskDue=$_GET['task_due']??'';
if (!is_string($taskDue)||!isset($dueOptions[$taskDue])) $taskDue='';
$sortOptions=['task_deadline'=>'Scadenza task più vicina','status'=>'Stato e scadenza progetto','tasks'=>'Più task da completare','deadline'=>'Scadenza progetto più vicina'];
$sort=$_GET['sort']??($_SESSION['project_sort']??'status');
if (!is_string($sort)||!isset($sortOptions[$sort])) $sort='status';
$_SESSION['project_sort']=$sort;
$openTaskFilter=$roadmapReady?' AND NOT EXISTS (SELECT 1 FROM roadmap_task_links rl WHERE rl.task_id=t.id AND rl.is_missing=1)':'';
$orderBy=match($sort) {
    'task_deadline'=>'next_task_due IS NULL,next_task_due,p.due_date IS NULL,p.due_date,p.id DESC',
    'tasks'=>'remaining_tasks DESC,p.due_date IS NULL,p.due_date,p.id DESC',
    'deadline'=>'p.due_date IS NULL,p.due_date,p.id DESC',
    default=>"CASE p.status WHEN 'active' THEN 0 WHEN 'paused' THEN 1 ELSE 2 END,p.due_date IS NULL,p.due_date,p.id DESC",
};
// Fixed predicates and bound dates: completed/missing tasks never influence urgency.
$duePredicate=match($taskDue) {
    'urgent'=>'t.due_date<=?', 'overdue'=>'t.due_date<?', 'today'=>'t.due_date=?',
    'week'=>'t.due_date BETWEEN ? AND ?', 'undated'=>'t.due_date IS NULL', default=>'',
};
$dueParams=match($taskDue) {
    'urgent'=>[$weekEnd], 'overdue','today'=>[$today], 'week'=>[$today,$weekEnd], default=>[],
};
$projectWhere=$duePredicate!==''?" WHERE EXISTS (SELECT 1 FROM tasks t WHERE t.project_id=p.id AND t.status<>'completed'".$openTaskFilter.' AND '.$duePredicate.')':'';
?>
<section class="card projects-toolbar no-print" aria-label="Ricerca, ordinamento e strumenti progetti">
<div class="projects-controls">
<?php list_toolbar('projects-list','Cerca progetto o cliente',$projectStates); ?>
<form method="get" action="<?=e(url('projects'))?>" class="project-sort">
<input type="hidden" name="page" value="projects">
<label class="field project-order"><span>Ordina progetti per</span>
<select id="project-sort" name="sort"><?php foreach($sortOptions as $value=>$label): ?><option value="<?=e($value)?>" <?=$sort===$value?'selected':''?>><?=e($label)?></option><?php endforeach; ?></select></label>
<label class="field project-due-filter"><span>Scadenze dei task aperti</span><select name="task_due" aria-label="Scadenze dei task aperti"><?php foreach($dueOptions as $value=>$label): ?><option value="<?=e($value)?>" <?=$taskDue===$value?'selected':''?>><?=e($label)?></option><?php endforeach; ?></select></label>
<button class="button secondary" type="submit">Applica</button>
<?php if($taskDue!==''): ?><a class="button secondary" href="<?=e(url('projects',['sort'=>$sort]))?>">Tutte le scadenze</a><?php endif; ?>
</form>
<button type="button" class="button secondary project-density-toggle" data-project-density hidden aria-pressed="false">Vista compatta</button>
</div>
<p class="project-filter-help">Le scadenze considerano solo i task aperti, esclusi quelli assenti dalla roadmap. «Entro 7 giorni» include oggi e il settimo giorno; lo stato del progetto si filtra separatamente.</p>
<div class="projects-toolbar-footer">
<?php require __DIR__.'/roadmap-prompt.php'; ?>
<button type="button" class="button secondary" data-copy-roadmap hidden>Copia prompt roadmap</button>
</div>
</section>
<div class="grid project-list" id="projects-list">
<?php
$list=rows("SELECT p.*,c.name client_name,(SELECT COUNT(*) FROM tasks t WHERE t.project_id=p.id AND t.status<>'completed'".$openTaskFilter.") remaining_tasks,(SELECT MIN(t.due_date) FROM tasks t WHERE t.project_id=p.id AND t.status<>'completed'".$openTaskFilter.") next_task_due FROM projects p LEFT JOIN clients c ON c.id=p.client_id".$projectWhere." ORDER BY ".$orderBy,$dueParams);
$projectIds=array_map(static fn($project)=>(int)$project['id'],$list);
$projectRepositories=[];$tasksByProject=[];
if($projectIds){
    $placeholders=implode(',',array_fill(0,count($projectIds),'?'));
    if($roadmapReady){
        foreach(rows('SELECT * FROM project_repositories WHERE project_id IN ('.$placeholders.')',$projectIds) as $connection) $projectRepositories[(int)$connection['project_id']]=$connection;
        $taskRows=rows('SELECT t.*,r.external_id,r.is_missing,r.position FROM tasks t LEFT JOIN roadmap_task_links r ON r.task_id=t.id WHERE t.project_id IN ('.$placeholders.') ORDER BY t.project_id,t.is_done,t.due_date IS NULL,t.due_date,r.position,t.id',$projectIds);
    }else{
        $taskRows=rows('SELECT * FROM tasks WHERE project_id IN ('.$placeholders.') ORDER BY project_id,is_done,due_date IS NULL,due_date,id',$projectIds);
    }
    foreach($taskRows as $task) $tasksByProject[(int)$task['project_id']][]=$task;
}
foreach($list as $project):
$repository=$projectRepositories[(int)$project['id']]??null;
$tasks=$tasksByProject[(int)$project['id']]??[];
$missingTasks=array_filter($tasks,fn($task)=>!empty($task['is_missing']));
$tasks=array_values(array_filter($tasks,fn($task)=>empty($task['is_missing'])));
$total=count($tasks);$done=count(array_filter($tasks,fn($task)=>task_status($task)==='completed'));$inProgress=count(array_filter($tasks,fn($task)=>task_status($task)==='in_progress'));
$remaining=$total-$done;$percent=$total?(int)floor($done/$total*100):0;
$upcoming=array_values(array_filter($tasks,fn($task)=>task_status($task)!=='completed'));
$datedTasks=array_values(array_filter($upcoming,fn($task)=>!empty($task['due_date'])));
usort($datedTasks,fn($a,$b)=>[$a['due_date'],$a['id']]<=>[$b['due_date'],$b['id']]);
$nextDueTask=$datedTasks[0]??null;
$taskOverdue=$nextDueTask && $nextDueTask['due_date']<$today;
$overdueCount=count(array_filter($datedTasks,fn($task)=>$task['due_date']<$today));
$soonCount=count(array_filter($datedTasks,fn($task)=>$task['due_date']>=$today && $task['due_date']<=$weekEnd));
$urgency=$taskOverdue?'overdue':($soonCount?'soon':'none');
$dueLabel=$taskOverdue?'Scaduto il':(($nextDueTask['due_date']??null)===$today?'Oggi':(($nextDueTask['due_date']??null)===$todayDate->modify('+1 day')->format('Y-m-d')?'Domani':'Scadenza più vicina'));
usort($upcoming,fn($a,$b)=>(task_status($a)==='in_progress'?0:1)<=>(task_status($b)==='in_progress'?0:1));
$overdue=$remaining>0 && !empty($project['due_date']) && $project['due_date']<$today && $project['status']==='active';
$themeIndex=((int)$project['id']-1)%count($projectThemes);
?>
<details class="card project-card" <?=in_array($addedTask,array_column($tasks,'id'))?'open':''?> id="project-<?=e($project['id'])?>" aria-labelledby="project-title-<?=e($project['id'])?>" data-task-urgency="<?=$urgency?>" data-project-theme="<?=$projectThemes[$themeIndex]?>" data-list-item data-list-state="<?=e($project['status'])?>" data-list-text="<?=e($project['name'].' '.($project['client_name']??'Personale'))?>">
<summary class="project-summary">
<?=ui_icon($projectSymbols[$themeIndex],'project-watermark')?>
<div class="project-heading"><div class="project-identity"><span class="project-emblem"><?=ui_icon($projectSymbols[$themeIndex])?></span><div><div class="actions project-badges"><span class="badge <?=e($project['status'])?>"><?=e($projectStates[$project['status']])?></span><span class="project-client"><?=e($project['client_name']??'Personale')?></span></div><h2 id="project-title-<?=e($project['id'])?>"><?=e($project['name'])?></h2></div></div></div>
<div class="project-overview">
<div class="project-remaining"><strong><?=$remaining?></strong><span>task da completare</span></div>
<div class="project-progress"><div><strong><?=$percent?>%</strong><span class="muted"><?=$done?> di <?=$total?> completati</span></div><progress value="<?=$done?>" max="<?=max(1,$total)?>" aria-label="Avanzamento task di <?=e($project['name'])?>"></progress><span class="project-progress-caption"><?=$inProgress?> in corso · <?=$remaining-$inProgress?> da fare</span></div>
</div>
<div class="project-deadlines">
<?php if($overdueCount||$soonCount): ?><div class="project-urgency <?=$taskOverdue?'is-overdue':'is-soon'?>"><?=ui_icon('tasks')?><strong><?php if($overdueCount): ?><?=$overdueCount?> task <?=$overdueCount===1?'scaduto':'scaduti'?><?php endif; ?><?php if($overdueCount&&$soonCount): ?> · <?php endif; ?><?php if($soonCount): ?><?=$soonCount?> task in scadenza entro 7 giorni<?php endif; ?></strong></div><?php endif; ?>
<div class="project-deadline <?=$overdue?'is-overdue':''?>"><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/></svg><?php if($project['due_date']): ?><span>Progetto · <?=$overdue?'Scaduto il':'Scadenza'?> <time datetime="<?=e($project['due_date'])?>"><?=e(date('d/m/Y',strtotime($project['due_date'])))?></time></span><?php else: ?><span>Progetto · Nessuna scadenza</span><?php endif; ?></div>
<div class="project-task-deadline <?=$taskOverdue?'is-overdue':($soonCount?'is-soon':'')?>"><?php if($nextDueTask): ?><span>Task · <?=e($dueLabel)?> <time datetime="<?=e($nextDueTask['due_date'])?>"><?=e(date('d/m/Y',strtotime($nextDueTask['due_date'])))?></time> · <?=e($nextDueTask['title'])?></span><?php else: ?><span>Task · Nessuna scadenza per i task aperti</span><?php endif; ?></div>
</div>
<span class="project-toggle"><span class="project-toggle-open">Apri dettagli</span><span class="project-toggle-close">Chiudi dettagli</span><svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m6 9 6 6 6-6"/></svg></span>
</summary>
<div class="project-details">
<div class="actions project-detail-actions"><a class="button secondary" href="<?=e(url('projects',['edit'=>$project['id']]))?>" aria-label="Modifica progetto <?=e($project['name'])?>" title="Modifica progetto">Modifica progetto</a></div>
<div class="project-next">
<h3><span class="project-next-label"><?=ui_icon('target')?>Prossimi passi</span><?php if($remaining>3): ?><span class="muted">3 di <?=$remaining?></span><?php endif; ?></h3>
<?php if($upcoming): ?><ul><?php foreach(array_slice($upcoming,0,3) as $task):$status=task_status($task); ?><li><span class="task-indicator <?=e($status)?>" aria-hidden="true"></span><div><strong><?=e($task['title'])?></strong><small><?=$taskStates[$status]?><?php if(!empty($task['due_date'])): ?> · <?=e(date('d/m/Y',strtotime($task['due_date'])))?><?php endif; ?></small></div></li><?php endforeach; ?></ul>
<?php elseif($total): ?><p class="project-clear"><span aria-hidden="true">✓</span> Tutti i task completati.</p><?php else: ?><p class="project-empty muted">Nessun task ancora. Aggiungi il primo passo.</p><?php endif; ?>
</div>
<details class="project-tasks" <?=in_array($addedTask,array_column($tasks,'id'))?'open':''?>><summary class="section-heading"><span>Tutti i task <span class="task-count"><?=$total?></span></span><span class="muted"><?=$remaining?> aperti · <?=$done?> completati</span></summary>
<?php if(!$tasks): ?><p class="project-empty muted">Nessun task ancora. Aggiungi il primo passo.</p><?php endif; ?>
<?php foreach($tasks as $task):$status=task_status($task); ?>
<div class="task-row task-editor"><div class="task-description"><strong <?=$status==='completed'?'style="text-decoration:line-through"':''?>><?=e($task['title'])?></strong><?php if(isset($task['external_id'])): ?><small class="muted">Git · <?=e($task['external_id'])?></small><?php endif; ?><small class="muted">Scadenza: <?php if(!empty($task['due_date'])): ?><time datetime="<?=e($task['due_date'])?>"><?=e(date('d/m/Y',strtotime($task['due_date'])))?></time><?php else: ?>non impostata<?php endif; ?></small><span class="badge <?=e($status)?>"><?=e($taskStates[$status])?></span></div>
<?php if(!isset($task['external_id'])): ?><div class="task-actions"><?php start_form('update_task_status',$task['id']); ?><div class="actions task-status-control"><?php select_field('status','Stato task',$taskStates,$status); ?><button class="button secondary">Aggiorna stato</button></div></form><div class="task-delete"><?php delete_form('delete_task',(int)$task['id'],'Elimina task'); ?></div></div><?php endif; ?></div>
<?php endforeach; ?>
</details>
<details class="task-create"><summary>+ Nuovo task</summary>
<?php start_form('save_task'); ?><input type="hidden" name="project_id" value="<?=e($project['id'])?>"><div class="form-grid">
<?php field('title','Nuovo task','','text',true);field('due_date','Scadenza task','','date');select_field('status','Stato iniziale',$taskStates,'todo'); ?>
</div><p class="muted">La scadenza del task è indipendente da quella del progetto: se lasci la data vuota, il task resta senza scadenza. Tutti i task salvati sono nell’elenco «Tutti i task»; l’anteprima mostra solo tre prossimi passi. Le <a href="<?=e(url('notifications'))?>">notifiche</a> mostrano solo le scadenze nell’intervallo configurato dei progetti attivi e dei task non completati.</p><button class="button">+ Aggiungi task</button></form></details>
<?php if(trim($project['description'])!==''): ?><details class="project-notes"><summary>Note del progetto</summary><p><?=nl2br(e($project['description']))?></p></details><?php endif; ?>
<?php if($roadmapReady): require __DIR__.'/project-repository.php'; endif; ?>
<?php if($missingTasks): ?><details class="repository-missing"><summary><?=count($missingTasks)?> task assenti dalla roadmap</summary><p class="muted">Conservati fuori dai conteggi. Puoi eliminare quelli superati. Se un ID ricompare nella roadmap sarà importato nuovamente.</p><?php if(count($missingTasks)>1): ?><form class="missing-tasks-bulk" method="post" action="<?=e(url())?>" data-confirm="Eliminare tutti i task attualmente assenti dalla roadmap di questo progetto? Questa operazione è definitiva. I task presenti nella roadmap e quelli manuali saranno conservati."><?=csrf_field()?><input type="hidden" name="action" value="delete_missing_tasks"><input type="hidden" name="project_id" value="<?=e($project['id'])?>"><button class="button danger" type="submit">Elimina tutti i task assenti (<?=count($missingTasks)?>)</button></form><?php endif; ?><?php foreach($missingTasks as $task): ?><div class="task-row"><div><strong><?=e($task['title'])?></strong><small class="muted">Git · <?=e($task['external_id'])?> · Assente dalla roadmap</small></div><form method="post" action="<?=e(url())?>" data-confirm="Eliminare questo task assente dalla roadmap? Questa operazione è definitiva."><?=csrf_field()?><input type="hidden" name="action" value="delete_missing_task"><input type="hidden" name="id" value="<?=e($task['id'])?>"><input type="hidden" name="project_id" value="<?=e($project['id'])?>"><button class="button danger" type="submit">Elimina task assente</button></form></div><?php endforeach; ?></details><?php endif; ?>
<div class="project-manage"><?php delete_form('delete_project',(int)$project['id'],'Elimina progetto'); ?></div>
</div>
</details>
<?php endforeach;if(!$list): ?><section class="card empty"><?php if($taskDue!==''): ?><h2>Nessun progetto con queste scadenze.</h2><p>Prova un altro intervallo oppure torna a tutte le scadenze.</p><a class="button secondary" href="<?=e(url('projects',['sort'=>$sort]))?>">Mostra tutti i progetti</a><?php else: ?><h2>Fai spazio al prossimo progetto.</h2><p>Crea un progetto personale oppure collegalo a un cliente.</p><?php endif; ?></section><?php endif; ?>
</div>
