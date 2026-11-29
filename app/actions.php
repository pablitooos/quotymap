<?php
declare(strict_types=1);
if (!defined('STUDIO_APP')) { http_response_code(404); exit; }
if ($_SERVER['REQUEST_METHOD'] !== 'POST') return;
function input(string $key,int $max=10000): string { $v=$_POST[$key]??''; if (!is_string($v)) throw new InvalidArgumentException('Valore non valido.'); $v=trim($v); if (strlen($v)>$max) throw new InvalidArgumentException('Testo troppo lungo.'); return $v; }
function required(string $key,int $max=190): string { $v=input($key,$max); if ($v==='') throw new InvalidArgumentException('Compila tutti i campi obbligatori.'); return $v; }
function id_input(string $key='id'): int { $raw=$_POST[$key]??0; if ($raw==='') return 0; $v=filter_var($raw,FILTER_VALIDATE_INT,['options'=>['min_range'=>0]]); if ($v===false) throw new InvalidArgumentException('Identificativo non valido.'); return $v; }
function date_input(string $key,bool $required=false): ?string { $v=input($key,10); if ($v===''&&!$required) return null; $d=DateTimeImmutable::createFromFormat('!Y-m-d',$v); if (!$d||$d->format('Y-m-d')!==$v) throw new InvalidArgumentException('Data non valida.'); return $v; }
function choice(string $key,array $allowed): string { $v=input($key); if (!in_array($v,$allowed,true)) throw new InvalidArgumentException('Stato non valido.'); return $v; }
function execute_sql(string $sql,array $values=[]): PDOStatement { $s=db()->prepare($sql); $s->execute($values); return $s; }
function affected(PDOStatement $s): void { if ($s->rowCount()<1) throw new InvalidArgumentException('Elemento non trovato.'); }
function exists_id(string $table,int $id): void { if (!$id||!execute_sql("SELECT id FROM $table WHERE id=?",[$id])->fetchColumn()) throw new InvalidArgumentException('Elemento non trovato.'); }
$target='dashboard';
try {
$action=input('action',40);
$target=match($action){'setup_admin','login'=>'login','save_client','delete_client'=>'clients','save_quote','delete_quote'=>'quotes','save_project','delete_project','save_task','toggle_task','update_task_status','delete_task','delete_missing_task','delete_missing_tasks','save_repository','disconnect_repository','sync_repository'=>'projects','save_notification_settings','test_notification_email','save_settings','change_password','upload_logo','remove_logo'=>'settings','save_description','delete_description'=>'quote-items','read_notification'=>'notifications',default=>'dashboard'};
    if (!isset($_SESSION['csrf'])||!is_string($_POST['csrf']??null)||!hash_equals($_SESSION['csrf'],$_POST['csrf'])) throw new InvalidArgumentException('Sessione scaduta. Ricarica la pagina e riprova.');
    if ($action==='setup_admin') {
        if (db()->query('SELECT COUNT(*) FROM users')->fetchColumn()) throw new InvalidArgumentException('Amministratore già configurato.');
        $name=required('name',150); $email=required('email',190); $password=input('password',4096);
        if (!filter_var($email,FILTER_VALIDATE_EMAIL)||!preg_match('//u',$password)||mb_strlen($password,'UTF-8')<12) throw new InvalidArgumentException('Inserisci una email valida e una password di almeno 12 caratteri.');
        execute_sql('INSERT INTO users (name,email,password_hash) VALUES (?,?,?)',[$name,$email,password_hash($password,PASSWORD_DEFAULT)]);
        auth_sign_in((int)db()->lastInsertId()); redirect();
    }
    if ($action==='login') {
        auth_reserve_attempt();
        $user=execute_sql('SELECT * FROM users WHERE email=?',[input('email',190)])->fetch();
        $hash=$user['password_hash']??'$2y$10$StiCCAviUTrGmFtUxbzdI.JW0ug4AIqFE0eLLStvTUKvXyd9q6l5e';
        $valid=password_verify(input('password',4096),$hash);
        if (!$user||!$valid) throw new InvalidArgumentException('Email o password errata.');
        $remember=input('remember',1)==='1';
        auth_clear_attempts();
        auth_forget_remembered();
        auth_sign_in((int)$user['id']);
        if ($remember) auth_remember_user($user);
        redirect();
    }
    require_login();
    switch ($action) {
        case 'logout': auth_sign_out(); redirect('login');
        case 'save_client':
            $id=id_input(); $data=[required('name'),input('email',190),input('phone',80),input('company',190),input('address'),input('vat_number',80),input('notes')];
            if ($data[1]!==''&&!filter_var($data[1],FILTER_VALIDATE_EMAIL)) throw new InvalidArgumentException('Email non valida.');
            if ($id) { exists_id('clients',$id); execute_sql('UPDATE clients SET name=?,email=?,phone=?,company=?,address=?,vat_number=?,notes=? WHERE id=?',[...$data,$id]); }
            else execute_sql('INSERT INTO clients (name,email,phone,company,address,vat_number,notes) VALUES (?,?,?,?,?,?,?)',$data);
            break;
        case 'delete_client': affected(execute_sql('DELETE FROM clients WHERE id=?',[id_input()])); break;
        case 'save_quote':
            $id=id_input(); $client=id_input('client_id'); exists_id('clients',$client);
            if ($id && execute_sql('SELECT id FROM projects WHERE quote_id=? AND (client_id IS NULL OR client_id<>?) LIMIT 1',[$id,$client])->fetchColumn()) throw new InvalidArgumentException('Il preventivo è collegato a un progetto: mantieni lo stesso cliente oppure scollega prima il preventivo dal progetto.');
            $tax=filter_var(str_replace(',','.',input('tax_rate',20)),FILTER_VALIDATE_FLOAT); if ($tax===false||$tax<0||$tax>100||$tax!==round($tax,2)) throw new InvalidArgumentException('IVA non valida: usa al massimo due decimali.');
            $tax=round($tax,2);
            $data=[$client,required('number',50),required('title'),choice('status',['draft','sent','accepted','rejected']),date_input('issue_date',true),date_input('valid_until'),input('notes'),$tax];
            $descriptions=$_POST['item_description']??[]; $quantities=$_POST['item_quantity']??[]; $prices=$_POST['item_price']??[];
            if (!is_array($descriptions)||!is_array($quantities)||!is_array($prices)||count($descriptions)>200) throw new InvalidArgumentException('Righe preventivo non valide.');
            $items=[]; foreach ($descriptions as $i=>$description) {
                if (!is_string($description)) throw new InvalidArgumentException('Descrizione non valida.'); $description=trim($description); if ($description==='') continue;
                if (!is_scalar($quantities[$i]??null)||!is_scalar($prices[$i]??null)) throw new InvalidArgumentException('Quantità o prezzo non valido.');
                $q=filter_var(str_replace(',','.',(string)($quantities[$i]??'')),FILTER_VALIDATE_FLOAT); $p=filter_var(str_replace(',','.',(string)($prices[$i]??'')),FILTER_VALIDATE_FLOAT);
                if (strlen($description)>10000||$q===false||$p===false||!is_finite($q)||!is_finite($p)||$q<0.001||$q>999999999||$p<0||$p>9999999999||$q!==round($q,3)||$p!==round($p,2)) throw new InvalidArgumentException('Quantità o prezzo non valido.');
                $items[]=[$description,round($q,3),round($p,2)];
            }
            if (!$items) throw new InvalidArgumentException('Aggiungi almeno una voce al preventivo.');
            if ($data[5]!==null&&$data[5]<$data[4]) throw new InvalidArgumentException('La data di validità non può precedere la data di emissione.');
            db()->beginTransaction();
            if ($id) remember_existing_quote_descriptions($id);
            remember_quote_descriptions(array_column($items,0));
            if ($id) { exists_id('quotes',$id); execute_sql('UPDATE quotes SET client_id=?,number=?,title=?,status=?,issue_date=?,valid_until=?,notes=?,tax_rate=? WHERE id=?',[...$data,$id]); execute_sql('DELETE FROM quote_items WHERE quote_id=?',[$id]); }
            else { execute_sql('INSERT INTO quotes (client_id,number,title,status,issue_date,valid_until,notes,tax_rate) VALUES (?,?,?,?,?,?,?,?)',$data); $id=(int)db()->lastInsertId(); }
            foreach ($items as $item) execute_sql('INSERT INTO quote_items (quote_id,description,quantity,unit_price) VALUES (?,?,?,?)',[$id,...$item]);
            db()->commit(); break;
        case 'delete_quote': $id=id_input(); db()->beginTransaction(); remember_existing_quote_descriptions($id); affected(execute_sql('DELETE FROM quotes WHERE id=?',[$id])); db()->commit(); break;
        case 'save_project':
            $id=id_input(); require_project_schema(); $client=id_input('client_id')?:null; if ($client) exists_id('clients',$client); $quote=id_input('quote_id')?:null;
            if ($quote&&!$client) throw new InvalidArgumentException('Un progetto personale non può essere collegato a un preventivo cliente.');
            if ($quote&&!execute_sql('SELECT id FROM quotes WHERE id=? AND client_id=?',[$quote,$client])->fetchColumn()) throw new InvalidArgumentException('Il preventivo deve appartenere al cliente selezionato.');
            $data=[$client,$quote,required('name'),choice('status',['active','completed','paused']),input('description'),date_input('due_date')];
            if ($id) { exists_id('projects',$id); execute_sql('UPDATE projects SET client_id=?,quote_id=?,name=?,status=?,description=?,due_date=? WHERE id=?',[...$data,$id]); }
            else execute_sql('INSERT INTO projects (client_id,quote_id,name,status,description,due_date) VALUES (?,?,?,?,?,?)',$data);
            break;
        case 'delete_project': affected(execute_sql('DELETE FROM projects WHERE id=?',[id_input()])); break;
        case 'save_repository':
            $id=id_input(); exists_id('projects',$id);
            $path=isset($_POST['roadmap_mode'])?(choice('roadmap_mode',['auto','custom'])==='auto'?'':required('roadmap_path',500)):input('roadmap_path',500);
            roadmap_save_connection($id,['owner'=>required('owner',190),'repo'=>required('repo',190),'branch'=>input('branch',255),'roadmap_path'=>$path,'enabled'=>isset($_POST['enabled'])?1:0]);
            break;
        case 'disconnect_repository': roadmap_disconnect(id_input()); break;
        case 'sync_repository':
            $id=id_input(); exists_id('projects',$id);
            $counts=roadmap_sync($id);
            flash('Sincronizzazione Git completata: '.$counts['created'].' nuovi, '.$counts['updated'].' aggiornati, '.$counts['missing'].' assenti, '.$counts['unchanged'].' invariati.');
            header('Location: '.url('projects').'#project-'.$id); exit;
        case 'save_task':
            $project=id_input('project_id'); require_project_schema(); exists_id('projects',$project);
            $status=isset($_POST['status'])?choice('status',['todo','in_progress','completed']):'todo';
            $due=date_input('due_date');
            execute_sql('INSERT INTO tasks (project_id,title,is_done,status,due_date) VALUES (?,?,?,?,?)',[$project,required('title',500),(int)($status==='completed'),$status,$due]);
            $taskId=(int)db()->lastInsertId();
            flash('Operazione completata. Task aggiunto. Scadenza task: '.($due?date('d/m/Y',strtotime($due)):'non impostata').'.');
            header('Location: '.url('projects',['added_task'=>$taskId]).'#project-'.$project); exit;
        case 'toggle_task': require_project_schema(); roadmap_manual_task_action(id_input(),static fn($id)=>affected(execute_sql("UPDATE tasks SET status=IF(is_done=1,'todo','completed'),is_done=1-is_done WHERE id=?",[$id]))); break;
        case 'update_task_status': require_project_schema(); $status=choice('status',['todo','in_progress','completed']); roadmap_manual_task_action(id_input(),static fn($id)=>execute_sql('UPDATE tasks SET status=?,is_done=? WHERE id=?',[$status,(int)($status==='completed'),$id])); break;
        case 'delete_missing_tasks':
            $project=id_input('project_id');
            $deleted=roadmap_delete_missing_tasks($project);
            flash($deleted>0?'Eliminati '.$deleted.' task assenti dalla roadmap.':'Nessun task assente da eliminare.');
            header('Location: '.url('projects').'#project-'.$project); exit;
        case 'delete_missing_task':
            $project=id_input('project_id');
            roadmap_delete_missing_task($project,id_input());
            flash('Task assente eliminato.');
            header('Location: '.url('projects').'#project-'.$project); exit;
        case 'delete_task': roadmap_manual_task_action(id_input(),static fn($id)=>affected(execute_sql('DELETE FROM tasks WHERE id=?',[$id]))); break;
        case 'save_notification_settings':
            if (!is_string($_POST['smtp_password']??'')) throw new InvalidArgumentException('Password SMTP non valida.');
            notification_save(['days'=>input('notify_days',2),'port'=>input('smtp_port',5),'host'=>input('smtp_host',253),'security'=>input('smtp_security',10),'username'=>input('smtp_username',320),'password'=>$_POST['smtp_password']??'','sender'=>input('smtp_sender',254),'recipient'=>input('notify_recipient',254),'in_app'=>isset($_POST['notify_in_app']),'email_enabled'=>isset($_POST['notify_email']),'clear_password'=>isset($_POST['smtp_clear_password'])]); break;
        case 'test_notification_email':
            $smtp=notification_config();
            if ($smtp['host']==='' || $smtp['sender']==='' || $smtp['recipient']==='') throw new InvalidArgumentException('Salva prima la configurazione SMTP completa.');
            notification_smtp($smtp,"Email di prova da Preventivi. La connessione SMTP funziona.");
            flash('Email di prova accettata dal server SMTP.'); redirect('settings');
        case 'read_notification': notification_mark_read(required('notification_key',64)); break;
        case 'save_settings':
            db()->beginTransaction(); foreach (['business_name','business_email','business_phone','business_address','business_vat','quote_footer'] as $key) execute_sql('INSERT INTO settings (setting_key,setting_value) VALUES (?,?) ON DUPLICATE KEY UPDATE setting_value=VALUES(setting_value)',[$key,input($key)]); db()->commit(); break;
        case 'change_password':
            $current=input('current_password',4096); $password=input('new_password',4096); $confirmation=input('confirm_password',4096);
            if (!preg_match('//u',$password)||mb_strlen($password,'UTF-8')<12) throw new InvalidArgumentException('La nuova password deve contenere almeno 12 caratteri.');
            if (!hash_equals($password,$confirmation)) throw new InvalidArgumentException('La conferma della nuova password non coincide.');
            $user=execute_sql('SELECT password_hash FROM users WHERE id=?',[(int)$_SESSION['user_id']])->fetch();
            if (!$user||!password_verify($current,$user['password_hash'])) throw new InvalidArgumentException('La password attuale non è corretta.');
            execute_sql('UPDATE users SET password_hash=? WHERE id=?',[password_hash($password,PASSWORD_DEFAULT),(int)$_SESSION['user_id']]);
            auth_forget_remembered();
            auth_sign_in((int)$_SESSION['user_id']);
            break;
        case 'upload_logo': logo_save_upload(); break;
        case 'remove_logo': logo_remove(); break;
        case 'save_description': db()->beginTransaction(); save_quote_description(input('history_key',70),required('description',10000)); db()->commit(); break;
        case 'delete_description': db()->beginTransaction(); hide_quote_description(required('history_key',70)); db()->commit(); break;
        default: throw new InvalidArgumentException('Operazione non riconosciuta.');
    }
    flash('Operazione completata.');
} catch (Throwable $error) {
    if (db()->inTransaction()) db()->rollBack();
    $duplicate=$error instanceof PDOException&&($error->errorInfo[1]??0)===1062;
    $message=($error instanceof InvalidArgumentException || $error instanceof RoadmapSyncException) ? $error->getMessage() : ($duplicate ? 'Numero preventivo già esistente: scegline uno diverso.' : 'Impossibile salvare: controlla i dati. Clienti collegati a preventivi o progetti non possono essere eliminati; i numeri dei preventivi devono essere univoci.');
    if (!($error instanceof InvalidArgumentException) && !($error instanceof RoadmapSyncException)) error_log((string)$error);
    flash($message,'error');
}
redirect($target);
