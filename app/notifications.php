<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }

function notification_config(): array {
    $s=db()->prepare('SELECT setting_value FROM settings WHERE setting_key=?');
    $s->execute(['notify:config']);
    return (json_decode((string)$s->fetchColumn(),true) ?: []) + [
        'days'=>3,'in_app'=>true,'email_enabled'=>false,'host'=>'','port'=>587,
        'security'=>'starttls','username'=>'','password'=>'','sender'=>'','recipient'=>''
    ];
}
function notification_store(string $key,string $value): void {
    $s=db()->prepare('INSERT INTO settings (setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)');
    $s->execute([$key,$value]);
}
function notification_save(array $data): void {
    $old=notification_config();
    foreach (['days','port'] as $key) {
        $value=filter_var($data[$key]??null,FILTER_VALIDATE_INT);
        if ($value===false || $value<($key==='days'?0:1) || $value>($key==='days'?30:65535)) throw new InvalidArgumentException('Anticipo (0–30 giorni) o porta SMTP non validi.');
        $data[$key]=$value;
    }
    foreach (['host','security','username','password','sender','recipient'] as $key) {
        if (!is_string($data[$key]??null) || strlen($data[$key])>1000 || preg_match('/[\r\n\x00]/',$data[$key])) throw new InvalidArgumentException('Configurazione SMTP non valida.');
    }
    if (!in_array($data['security'],['starttls','tls'],true)) throw new InvalidArgumentException('Seleziona STARTTLS o TLS.');
    if ($data['host']!=='' && !filter_var($data['host'],FILTER_VALIDATE_DOMAIN,FILTER_FLAG_HOSTNAME)) throw new InvalidArgumentException('Host SMTP non valido: inserisci soltanto il nome host o IPv4.');
    foreach (['sender','recipient'] as $key) {
        if ($data[$key]!=='' && (!filter_var($data[$key],FILTER_VALIDATE_EMAIL) || preg_match('/[^\x21-\x7e]/',$data[$key]))) throw new InvalidArgumentException('Indirizzo email non valido.');
    }
    $data['password']=$data['password']!==''?$data['password']:(!empty($data['clear_password'])?'':$old['password']);
    $data['in_app']=!empty($data['in_app']);
    $data['email_enabled']=!empty($data['email_enabled']);
    if ($data['email_enabled'] && ($data['host']==='' || $data['sender']==='' || $data['recipient']==='' || ($data['username']!=='' && $data['password']===''))) throw new InvalidArgumentException('Completa host, mittente, destinatario e credenziali SMTP prima di abilitare le email.');
    unset($data['clear_password']);
    notification_store('notify:config',json_encode($data,JSON_THROW_ON_ERROR));
}
/** Current deadlines only: never persist business content in browser storage. */
function notification_deadlines(?array $config=null): array {
    $config??=notification_config();
    $today=(new DateTimeImmutable('today',new DateTimeZone('Europe/Rome')))->format('Y-m-d');
    $until=(new DateTimeImmutable($today))->modify('+'.(int)$config['days'].' days')->format('Y-m-d');
    $missing=roadmap_schema_ready()?' AND NOT EXISTS (SELECT 1 FROM roadmap_task_links l WHERE l.task_id=t.id AND l.is_missing=1)':'';
    $taskStatus=project_schema_ready()?"t.status<>'completed'":'t.is_done=0';
    $queries=[
        ['quote',"SELECT id,title,valid_until AS due_date FROM quotes WHERE status IN ('draft','sent') AND valid_until BETWEEN ? AND ?"],
        ['project',"SELECT id,name AS title,due_date FROM projects WHERE status='active' AND due_date BETWEEN ? AND ?"],
        ['task',"SELECT t.id,t.title,t.due_date,t.project_id FROM tasks t JOIN projects p ON p.id=t.project_id WHERE p.status='active' AND $taskStatus AND t.due_date BETWEEN ? AND ? $missing"]
    ];
    $result=[];
    foreach ($queries as [$type,$sql]) {
        $s=db()->prepare($sql);$s->execute([$today,$until]);
        foreach ($s as $row) {
            $row['type']=$type;
            $row['key']=hash('sha256',$type.':'.$row['id'].':'.$row['due_date']);
            $row['url']=$type==='quote'?url('quote',['id'=>$row['id']]):url('projects').'#project-'.($row['project_id']??$row['id']);
            $result[]=$row;
        }
    }
    usort($result,static fn($a,$b)=>[$a['due_date'],$a['type'],$a['id']]<=>[$b['due_date'],$b['type'],$b['id']]);
    return $result;
}
function notification_unread(array $items): array {
    $read=db()->query("SELECT setting_key FROM settings WHERE setting_key LIKE 'notify:read:%'")->fetchAll(PDO::FETCH_COLUMN);
    $read=array_fill_keys($read,true);
    return array_values(array_filter($items,static fn($item)=>!isset($read['notify:read:'.$item['key']])));
}
function notification_mark_read(string $key): void {
    if (!preg_match('/\A[a-f0-9]{64}\z/D',$key)) throw new InvalidArgumentException('Notifica non valida.');
    foreach (notification_deadlines() as $item) {
        if (hash_equals($item['key'],$key)) { notification_store('notify:read:'.$key,date('Y-m-d')); return; }
    }
    throw new InvalidArgumentException('Scadenza non più presente.');
}
/** TLS-only SMTP, bounded replies/timeouts, no server responses or credentials in errors. */
function notification_smtp(array $config,string $body): void {
    $socket=null;
    try {
        $context=stream_context_create(['ssl'=>['verify_peer'=>true,'verify_peer_name'=>true,'peer_name'=>$config['host'],'SNI_enabled'=>true]]);
        $socket=@stream_socket_client(($config['security']==='tls'?'tls':'tcp').'://'.$config['host'].':'.$config['port'],$errno,$errstr,10,STREAM_CLIENT_CONNECT,$context);
        if (!$socket) throw new RuntimeException();
        stream_set_timeout($socket,10);
        $reply=static function(array $expected) use ($socket): void {
            for ($i=0;$i<100;$i++) {
                $line=fgets($socket,2048);
                if ($line===false || !preg_match('/\A([0-9]{3})([ -])/',$line,$m) || !str_ends_with($line,"\r\n")) throw new RuntimeException();
                if ($m[2]===' ') { if (!in_array((int)$m[1],$expected,true)) throw new RuntimeException(); return; }
            }
            throw new RuntimeException();
        };
        $write=static function(string $data) use ($socket): void {
            while ($data!=='') { $n=fwrite($socket,$data); if (!$n) throw new RuntimeException(); $data=substr($data,$n); }
        };
        $command=static function(string $line,array $codes) use ($write,$reply): void { $write($line."\r\n"); $reply($codes); };
        $reply([220]);$command('EHLO localhost',[250]);
        if ($config['security']==='starttls') {
            $command('STARTTLS',[220]);
            if (@stream_socket_enable_crypto($socket,true,STREAM_CRYPTO_METHOD_TLS_CLIENT)!==true) throw new RuntimeException();
            $command('EHLO localhost',[250]);
        }
        if ($config['username']!=='') {
            $command('AUTH LOGIN',[334]);$command(base64_encode($config['username']),[334]);$command(base64_encode($config['password']),[235]);
        }
        $command('MAIL FROM:<'.$config['sender'].'>',[250]);
        $command('RCPT TO:<'.$config['recipient'].'>',[250,251]);$command('DATA',[354]);
        $message='Date: '.date(DATE_RFC2822)."\r\n".'Message-ID: <'.bin2hex(random_bytes(16)).'@localhost>'."\r\n".'From: <'.$config['sender'].">\r\nTo: <".$config['recipient'].">\r\nSubject: Scadenze imminenti - Preventivi\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=UTF-8\r\nContent-Transfer-Encoding: base64\r\n\r\n".chunk_split(base64_encode($body),76,"\r\n");
        $write($message.".\r\n");$reply([250]);
        // Acceptance of DATA is success even if the server closes before QUIT.
        @fwrite($socket,"QUIT\r\n");
    } catch (Throwable $error) {
        throw new InvalidArgumentException('Invio SMTP non riuscito. Verifica host, porta, TLS, credenziali e indirizzi.');
    } finally { if (is_resource($socket)) fclose($socket); }
}
function notification_send_daily(bool $dryRun=false): string {
    $config=notification_config();
    if (!$config['email_enabled']) return 'Email disabilitate.';
    $lock='notify:'.substr(hash('sha256',__DIR__),0,48);
    $s=db()->prepare('SELECT GET_LOCK(?,0)');$s->execute([$lock]);
    if (!(int)$s->fetchColumn()) return 'Invio già in corso.';
    try {
        $day=(new DateTimeImmutable('now',new DateTimeZone('Europe/Rome')))->format('Y-m-d');
        $s=db()->prepare('SELECT setting_value FROM settings WHERE setting_key=?');$s->execute(['notify:last_sent']);
        if ($s->fetchColumn()===$day) return 'Riepilogo già inviato oggi.';
        $items=notification_deadlines($config);
        if (!$items) return 'Nessuna scadenza imminente.';
        if ($dryRun) return 'Simulazione: '.count($items).' scadenze, nessuna email inviata.';
        $body="Scadenze imminenti (Europe/Rome)\n\n";
        foreach ($items as $item) $body.=$item['due_date'].' | '.['quote'=>'Preventivo','project'=>'Progetto','task'=>'Task'][$item['type']].' | '.preg_replace('/[\r\n]+/',' ',$item['title'])."\n";
        $body.="\nApri Preventivi per consultare i dettagli.\n";
        notification_smtp($config,$body);
        notification_store('notify:last_sent',$day);
        db()->exec("DELETE FROM settings WHERE setting_key LIKE 'notify:read:%' AND setting_value < DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 60 DAY),'%Y-%m-%d')");
        return 'Riepilogo inviato: '.count($items).' scadenze.';
    } finally { $s=db()->prepare('SELECT RELEASE_LOCK(?)');$s->execute([$lock]); }
}
