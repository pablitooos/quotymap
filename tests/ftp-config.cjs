// Validate patterns using the exact installed extension matcher, without connecting.
const fs=require('fs'),path=require('path');
const config=JSON.parse(fs.readFileSync(path.join(__dirname,'../.vscode/ftp-sync.json'),'utf8'));
const ignore=require(process.env.PREVENTIVI_FTP_MATCHER || path.join(require('os').homedir(), '.vscode/extensions/lukasz-wronski.ftp-sync-0.3.9/modules/is-ignored.js'));
const allowed=['index.php','.htaccess','app','app/actions.php','app/views/projects.php','app/.htaccess','assets','assets/app.js','assets/favicon.webp','config','config/example.php','config/.htaccess','storage','storage/.htaccess','storage/logos','storage/logos/'+ 'a'.repeat(32)+'.png'];
const blocked=['config/local.php','config/local.php.bak','.vscode/ftp-sync.json','.git/config','.github/prompts/next-task.prompt.md','database','database/schema.sql','database/migrations/001.sql','docs/DEPLOY.md','tests/browser_quotes.py','scripts/setup-local.sh','backups/dump.sql','assets/debug.log','app/actions.php~','app/actions.php.bak','storage/logos/.logo-temp','storage/logos/unsafe.php','README.md','preventivi.code-workspace','.env'];
let checks=0;
for(const prefix of ['', '/var/www/html/preventivi/','/public_html/preventivi/']){
 for(const file of allowed){if(ignore(prefix+file,config.allow,config.ignore))throw new Error('Runtime excluded: '+prefix+file);checks++;}
 for(const file of blocked){if(!ignore(prefix+file,config.allow,config.ignore))throw new Error('Private file allowed: '+prefix+file);checks++;}
}
if(config.uploadOnSave!==false||config.generatedFiles.extensionsToInclude.length||config.password)throw new Error('Unexpected auto-upload or stored password');
console.log('PASS '+checks+' FTP path/exclusion checks; auto-upload disabled; password not stored.');
