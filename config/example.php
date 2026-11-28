<?php
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
return [
    'db' => ['host'=>'127.0.0.1','port'=>3306,'name'=>'preventivi','user'=>'preventivi','password'=>'CAMBIA_QUESTA_PASSWORD'],
    // Usa '' nella document root oppure '/sottocartella' sulla VPS.
    'app' => ['base_path'=>'/preventivi'],
    // Facoltativo: sincronizzazione roadmap via cron. Credenziali solo sul server.
    // Token Gitea in sola lettura: read:user e read:repository per elenco e roadmap.
    'gitea' => [
        'base_url'=>'', // https://git.example.it, anche con sottocartella
        'token'=>'',
        'cf_access_client_id'=>'',
        'cf_access_client_secret'=>'',
        'allow_private_ips'=>false, // Lasciare false con Cloudflare Tunnel.
    ],
];
