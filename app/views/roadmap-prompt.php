<?php
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
$roadmapPrompt = @file_get_contents(__DIR__.'/../roadmap-prompt.txt');
?>
<?php if (is_string($roadmapPrompt) && trim($roadmapPrompt) !== ''): ?>
<details class="card roadmap-prompt no-print" id="roadmap-prompt" data-roadmap-prompt>
<summary>Prompt roadmap per Claude/Codex</summary>
<p class="muted" id="roadmap-prompt-help">Copia questo testo nella sessione Claude Code o Codex del progetto per preparare una roadmap leggibile da Preventivi. Dopo la modifica, pubblicala su Gitea con commit e push, poi usa Sincronizza Git.</p>
<label class="field" for="roadmap-prompt-text"><span>Prompt da copiare</span><textarea id="roadmap-prompt-text" rows="12" readonly spellcheck="false" aria-describedby="roadmap-prompt-help"><?=e($roadmapPrompt)?></textarea></label>
<p class="muted">Puoi anche selezionare il testo e copiarlo manualmente.</p>
</details>
<p class="muted no-print" data-roadmap-copy-status role="status" aria-live="polite" aria-atomic="true"></p>
<?php else: ?>
<p class="alert">Prompt roadmap non disponibile. Ripristina il file del prompt nell’applicazione.</p>
<?php endif; ?>
