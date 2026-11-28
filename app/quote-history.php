<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

function remember_quote_descriptions(array $descriptions): void {
    $save=db()->prepare('INSERT IGNORE INTO settings (setting_key,setting_value) VALUES (?,?)');
    $hidden=db()->prepare('SELECT 1 FROM settings WHERE setting_key=?');
    foreach ($descriptions as $description) {
        $description=trim((string)$description);
        if ($description==='') continue;
        $key=quote_description_key($description);
        $hidden->execute(['qhide:'.substr($key,6)]);
        if (!$hidden->fetchColumn()) $save->execute([$key,$description]);
    }
}
function remember_existing_quote_descriptions(?int $quoteId=null): void {
    $sql='SELECT DISTINCT description FROM quote_items';
    $query=db()->prepare($sql.($quoteId===null?'':' WHERE quote_id=?'));
    $query->execute($quoteId===null?[]:[$quoteId]);
    remember_quote_descriptions($query->fetchAll(PDO::FETCH_COLUMN));
}
function quote_description_history(): array {
    return db()->query("SELECT setting_value FROM settings WHERE setting_key LIKE 'qdesc:%' ORDER BY setting_value")->fetchAll(PDO::FETCH_COLUMN);
}

function quote_description_key(string $description): string {
    $normalized=mb_strtolower(preg_replace('/\s+/u',' ',trim($description))??trim($description),'UTF-8');
    return 'qdesc:'.hash('sha256',$normalized);
}
function validate_description_key(string $key): void {
    if (!preg_match('/\Aqdesc:[a-f0-9]{64}\z/D',$key)) throw new InvalidArgumentException('Voce non valida.');
}
function hide_quote_description(string $key): void {
    validate_description_key($key);
    $hide=db()->prepare('INSERT INTO settings(setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)');
    $hide->execute(['qhide:'.substr($key,6),'1']);
    $delete=db()->prepare('DELETE FROM settings WHERE setting_key=?');$delete->execute([$key]);
}
function save_quote_description(string $oldKey,string $description): void {
    $newKey=quote_description_key($description);
    if ($oldKey!=='') {
        validate_description_key($oldKey);
        $check=db()->prepare('SELECT 1 FROM settings WHERE setting_key=?');$check->execute([$oldKey]);
        if (!$check->fetchColumn()) throw new InvalidArgumentException('Voce non trovata.');
        if ($oldKey!==$newKey) hide_quote_description($oldKey);
    }
    $delete=db()->prepare('DELETE FROM settings WHERE setting_key=?');$delete->execute(['qhide:'.substr($newKey,6)]);
    $save=db()->prepare('INSERT INTO settings(setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)');$save->execute([$newKey,$description]);
}
