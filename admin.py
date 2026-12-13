"""Private menu synchronization endpoint and local command-line client."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import io, json, os, secrets, sys, threading, time
import storage

ROOT=storage.ROOT
LIMIT=2_000_000


def key():
    configured=os.getenv('MENU_ADMIN_TOKEN')
    if configured:
        if len(configured)<32 or not configured.isascii():
            raise ValueError('MENU_ADMIN_TOKEN должен содержать не менее 32 символов ASCII')
        return configured
    path=ROOT/'data'/'.admin-key'
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        try:
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'w') as f:
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    value=path.read_text().strip()
    if len(value)<32:
        raise ValueError('Недействительный ключ администратора')
    return value


def authorized(token):
    return bool(token and token.isascii() and secrets.compare_digest(key(),token))


def update(csv_text):
    if not isinstance(csv_text,str) or not csv_text or len(csv_text.encode())>LIMIT:
        raise ValueError('Передайте непустой CSV до 2 МБ')
    rows=storage.load_stream(io.StringIO(csv_text.lstrip('\ufeff'),newline=''))
    try:
        with storage.connection() as db:
            storage.sync(db,rows)
            rev=storage.version(db)
    except Exception as exc:
        print('Ошибка сохранения каталога',repr(exc),file=sys.stderr,flush=True)
        raise ValueError('Загрузка отменена. Каталог сохранён без изменений, проверьте уникальность ID и названий.') from exc
    return dict(message='Каталог обновлён',rows=len(rows),version=rev,
                unknown=[r['name'] for r in rows if r['kcal'] is None])


def submit(path):
    body=json.dumps({'csv':Path(path).read_text(encoding='utf-8-sig')},ensure_ascii=False).encode()
    url='http://127.0.0.1:'+os.getenv('PORT','8765')+'/api/admin/import'
    req=Request(url,body,{'Content-Type':'application/json','X-Menu-Token':key()})
    try:
        with urlopen(req,timeout=25) as answer:
            return json.load(answer)
    except HTTPError as exc:
        raise ValueError(json.load(exc).get('error','Ошибка импорта')) from exc
    except URLError as exc:
        raise ValueError('Нет ответа сервера. Проверьте PORT и запуск CampusMeal.') from exc


def weekly():
    # The operator prepares a complete, approved CSV. Never reimport stale data.
    folder=ROOT/'inbox'
    last=None
    tz=timezone(timedelta(hours=3))
    while True:
        now=datetime.now(tz)
        if now.weekday()==0 and now.hour>=10 and last!=now.date():
            try:
                folder.mkdir(exist_ok=True)
                name=now.date().isoformat()
                file=folder/(name+'.csv')
                report=folder/(name+'.txt')
                if not report.exists():
                    if file.exists():
                        result=submit(file)
                        note=json.dumps(result,ensure_ascii=False)
                    else:
                        note='Пора проверить меню на раздаче. Файл не подготовлен. После проверки запустите python admin.py dishes.csv'
                    report.write_text(note,encoding='utf8')
                    print(note,flush=True)
                last=now.date()
            except Exception as exc:
                print('Плановая загрузка отменена:',exc,flush=True)
                if isinstance(exc,ValueError) and 'Нет ответа' not in str(exc):
                    last=now.date()
                    try:
                        report.write_text(str(exc),encoding='utf8')
                    except OSError:
                        pass
        time.sleep(30)


def start_timer():
    key()
    if os.getenv('WEEKLY_MENU','1')=='1':
        threading.Thread(target=weekly,daemon=True).start()


def main(path):
    try:
        print(json.dumps(submit(path),ensure_ascii=False,indent=2))
    except (OSError,ValueError) as exc:
        sys.exit('Загрузка не подтверждена. '+str(exc))


if __name__=='__main__':
    if len(sys.argv)!=2:
        sys.exit('python admin.py dishes.csv')
    main(sys.argv[1])
