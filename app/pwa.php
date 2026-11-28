<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
// Manifest and service worker are served by index.php: no rewrite rules, no extra
// upload paths, and the worker scope is automatically the application folder.
function pwa_base(): string { return rtrim((string)(config()['app']['base_path']??''),'/'); }
function pwa_version(): int {
    return max((int)@filemtime(__FILE__),(int)@filemtime(dirname(__DIR__).'/assets/app.css'),(int)@filemtime(dirname(__DIR__).'/assets/app.js'),(int)@filemtime(dirname(__DIR__).'/assets/icon-512.png'));
}
function pwa_manifest(): never {
    $base=pwa_base();
    $icon=fn(int $size,string $purpose)=>['src'=>$base.'/assets/icon-'.$size.'.png','sizes'=>$size.'x'.$size,'type'=>'image/png','purpose'=>$purpose];
    $manifest=[
        'id'=>$base.'/',
        'name'=>'Studio · Preventivi e progetti',
        'short_name'=>'Studio',
        'description'=>'Clienti, preventivi, progetti e task.',
        'lang'=>'it',
        'dir'=>'ltr',
        'start_url'=>url('dashboard'),
        'scope'=>$base.'/',
        'display'=>'standalone',
        'orientation'=>'any',
        'theme_color'=>'#152b3e',
        'background_color'=>'#f2f5f6',
        'icons'=>[$icon(192,'any'),$icon(512,'any'),$icon(192,'maskable'),$icon(512,'maskable')],
        'shortcuts'=>[
            ['name'=>'Nuovo preventivo','short_name'=>'Preventivo','url'=>url('quotes',['new'=>1]),'icons'=>[$icon(192,'any')]],
            ['name'=>'Progetti','url'=>url('projects'),'icons'=>[$icon(192,'any')]],
        ],
    ];
    header('Content-Type: application/manifest+json; charset=utf-8');
    header('Cache-Control: no-cache');
    echo json_encode($manifest,JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE|JSON_PRETTY_PRINT);
    exit;
}
function pwa_service_worker(): never {
    $base=pwa_base();
    $version=pwa_version();
    $assets=[
        $base.'/assets/app.css?v='.(int)@filemtime(dirname(__DIR__).'/assets/app.css'),
        $base.'/assets/app.js?v='.(int)@filemtime(dirname(__DIR__).'/assets/app.js'),
        $base.'/assets/favicon.webp',$base.'/assets/icon-192.png',$base.'/assets/icon-512.png',$base.'/assets/apple-touch-icon.png',
    ];
    $offline='<!doctype html><html lang="it"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#152b3e"><title>Offline · Studio</title>'
        .'<style>*{box-sizing:border-box}body{margin:0;min-height:100vh;min-height:100svh;display:grid;place-items:center;padding:calc(24px + env(safe-area-inset-top)) calc(24px + env(safe-area-inset-right)) calc(24px + env(safe-area-inset-bottom)) calc(24px + env(safe-area-inset-left));font:16px/1.6 system-ui,sans-serif;background:radial-gradient(ellipse at top,#d9eee9,transparent 70%),#f2f5f6;color:#203548}main{width:100%;max-width:400px;background:#fff;border:1px solid #dce5e8;border-radius:20px;padding:28px;text-align:center;box-shadow:0 16px 48px #2035480a}small{color:#286b5b;letter-spacing:.12em}h1{font-size:1.8rem;letter-spacing:-.04em}p{color:#5f7180}a{display:inline-block;margin-top:12px;padding:12px 20px;border-radius:10px;background:#147d70;color:#fff;text-decoration:none;font-weight:650;min-height:44px}a:focus-visible{outline:3px solid #147d70;outline-offset:4px}</style>'
        .'<main><small>STUDIO · IL TUO WORKSPACE</small><h1>Sei offline</h1><p>Ritrovi tutto appena torni online.</p><p>Per consultare e salvare clienti, preventivi e progetti serve una connessione. I tuoi dati non vengono salvati nella cache del dispositivo.</p><a href="">Riprova</a></main>';
    $js=<<<'JS'
'use strict';
const VERSION = __VERSION__;
const BASE = __BASE__;
const CACHE_PREFIX = 'studio-static-' + encodeURIComponent(BASE || '/') + ':';
const CACHE = CACHE_PREFIX + VERSION;
const ASSETS = __ASSETS__;
const OFFLINE = __OFFLINE__;
const OFFLINE_HEADERS = {
  'Content-Type': 'text/html; charset=utf-8',
  'Cache-Control': 'no-store',
  'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
};
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE).map(key => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});
// Only public static files are cached. Pages, the logo and form posts always go to the network:
// they contain business data and must never outlive the login session.
self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET') return;
  const url = new URL(request.url);
  if (url.origin !== location.origin) return;
  if (url.pathname.startsWith(BASE + '/assets/')) {
    event.respondWith(caches.open(CACHE).then(async cache => {
      const hit = await cache.match(request);
      if (hit) return hit;
      const response = await fetch(request);
      if (response.ok) {
        try { await cache.put(request, response.clone()); } catch { /* A full cache must not block the asset. */ }
      }
      return response;
    }));
    return;
  }
  if (request.mode === 'navigate') {
    event.respondWith(fetch(request).catch(() => new Response(OFFLINE, { status: 503, headers: OFFLINE_HEADERS })));
  }
});
JS;
    $js=strtr($js,[
        '__VERSION__'=>(string)$version,
        '__BASE__'=>json_encode($base,JSON_UNESCAPED_SLASHES),
        '__ASSETS__'=>json_encode($assets,JSON_UNESCAPED_SLASHES),
        '__OFFLINE__'=>json_encode($offline,JSON_UNESCAPED_SLASHES|JSON_UNESCAPED_UNICODE|JSON_HEX_TAG),
    ]);
    header('Content-Type: text/javascript; charset=utf-8');
    header('Cache-Control: no-cache');
    echo $js;
    exit;
}
