<?php
// Genera la risorsa runtime dalla fonte documentale; nessun accesso a DB o rete.
if (PHP_SAPI !== 'cli') { http_response_code(404); exit; }
$root = dirname(__DIR__);
$source = file_get_contents($root.'/docs/ROADMAP-PROMPT.md');
if ($source === false || preg_match_all('/^```text\R(.*?)^```$/ms', $source, $matches) !== 1) {
    fwrite(STDERR, "Atteso un solo blocco prompt text.\n"); exit(1);
}
$prompt = rtrim($matches[1][0])."\n";
$target = $root.'/app/roadmap-prompt.txt';
if (in_array('--check', $argv, true)) {
    if (!is_file($target) || file_get_contents($target) !== $prompt) {
        fwrite(STDERR, "Prompt runtime non aggiornato: php scripts/build-roadmap-prompt.php\n"); exit(1);
    }
    echo "Prompt runtime aggiornato.\n";
} elseif (file_put_contents($target, $prompt) === false) {
    exit(1);
} else {
    echo "Prompt runtime generato.\n";
}
