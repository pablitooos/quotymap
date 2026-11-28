<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

function logo_filename(): string {
    $query=db()->prepare('SELECT setting_value FROM settings WHERE setting_key=?');
    $query->execute(['business_logo']);
    return (string)($query->fetchColumn() ?: '');
}

function logo_path(string $filename): ?string {
    if (!preg_match('/\A[a-f0-9]{32}\.png\z/D', $filename)) return null;
    $path=dirname(__DIR__).'/storage/logos/'.$filename;
    return is_link($path) ? null : $path;
}

// Keep the stored reference intact when an image was not transferred/restored.
function logo_available_filename(): string {
    $filename=logo_filename();
    $path=logo_path($filename);
    if ($path===null || !is_file($path) || !is_readable($path)) return '';
    $info=@getimagesize($path);
    return $info && ($info['mime']??'')==='image/png' ? $filename : '';
}

function logo_save_upload(): void {
    $upload=$_FILES['business_logo'] ?? null;
    if ($upload === null || (isset($upload['error']) && $upload['error'] === UPLOAD_ERR_NO_FILE)) return;
    if (!is_array($upload) || !isset($upload['error']) || !is_int($upload['error'])) throw new InvalidArgumentException('Caricamento logo non valido.');
    if ($upload['error'] !== UPLOAD_ERR_OK) throw new InvalidArgumentException('Caricamento del logo non riuscito. Scegli un’immagine di massimo 2 MB.');
    $source=$upload['tmp_name'] ?? '';
    if (!is_string($source) || !is_uploaded_file($source)) throw new InvalidArgumentException('Caricamento logo non valido.');
    $size=filesize($source);
    if ($size === false || $size < 1 || $size > 2*1024*1024) throw new InvalidArgumentException('Il logo deve pesare al massimo 2 MB.');
    if (!extension_loaded('gd') || !class_exists('finfo')) throw new RuntimeException('Per caricare il logo abilita le estensioni PHP GD e Fileinfo sul server.');
    $mime=(new finfo(FILEINFO_MIME_TYPE))->file($source);
    $info=@getimagesize($source);
    if (!in_array($mime,['image/png','image/jpeg','image/webp'],true) || !$info || ($info['mime'] ?? '') !== $mime) throw new InvalidArgumentException('Scegli un logo PNG, JPEG o WebP valido.');
    [$width,$height]=$info;
    if ($width < 1 || $height < 1 || $width > 4096 || $height > 4096 || $width*$height > 16000000) throw new InvalidArgumentException('Il logo deve avere dimensioni massime di 4096 × 4096 pixel e 16 megapixel.');
    $bytes=file_get_contents($source);
    $original=$bytes !== false ? @imagecreatefromstring($bytes) : false;
    if ($original === false) throw new InvalidArgumentException('Impossibile leggere l’immagine del logo.');
    $ratio=min(1,1200/$width,400/$height);
    $target=imagecreatetruecolor(max(1,(int)round($width*$ratio)),max(1,(int)round($height*$ratio)));
    if ($target === false) { imagedestroy($original); throw new RuntimeException('Impossibile elaborare il logo.'); }
    $temp=null;
    $destination=null;
    try {
        imagealphablending($target,false);
        imagesavealpha($target,true);
        imagefill($target,0,0,imagecolorallocatealpha($target,255,255,255,127));
        if (!imagecopyresampled($target,$original,0,0,0,0,imagesx($target),imagesy($target),$width,$height)) throw new RuntimeException('Impossibile ridimensionare il logo.');
        $directory=dirname(__DIR__).'/storage/logos';
        if (!is_dir($directory) || !is_writable($directory)) throw new RuntimeException('La cartella privata dei loghi non è scrivibile. Verifica i permessi di storage/logos per PHP.');
        $filename=bin2hex(random_bytes(16)).'.png';
        $destination=$directory.'/'.$filename;
        $temp=tempnam($directory,'.logo-');
        if ($temp === false || !imagepng($target,$temp,6) || !chmod($temp,0644) || !rename($temp,$destination)) throw new RuntimeException('Impossibile salvare il logo. Verifica i permessi di storage/logos.');
        $temp=null;
        $old=logo_filename();
        $query=db()->prepare('INSERT INTO settings (setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)');
        $query->execute(['business_logo',$filename]);
        $destination=null;
        $oldPath=logo_path($old);
        if ($oldPath !== null && is_file($oldPath)) @unlink($oldPath);
    } finally {
        imagedestroy($original);
        imagedestroy($target);
        if (is_string($temp) && is_file($temp)) @unlink($temp);
        if (is_string($destination) && is_file($destination)) @unlink($destination);
    }
}

function logo_remove(): void {
    $old=logo_filename();
    $query=db()->prepare('DELETE FROM settings WHERE setting_key=?');
    $query->execute(['business_logo']);
    $path=logo_path($old);
    if ($path !== null && is_file($path)) @unlink($path);
}

function logo_response(): never {
    require_login();
    $path=logo_path(logo_available_filename());
    if ($path === null || !is_file($path) || !is_readable($path)) { http_response_code(404); exit; }
    header('Content-Type: image/png');
    header('Cache-Control: no-store, private');
    header('Content-Disposition: inline; filename="logo.png"');
    header('Content-Length: '.filesize($path));
    readfile($path);
    exit;
}
