"""Recreate only the packaged local demo, preserving an existing local file."""
from datetime import datetime
import os, shutil, tempfile
from pathlib import Path
import storage


def rebuild():
    if storage.PG or os.getenv('APP_ENV')=='production' or os.getenv('MEAL_DB'):
        raise SystemExit('Только для стандартной учебной SQLite')
    target=storage.ROOT/'data'/'campus.sqlite3'
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        storage.DB=Path(tmp)/'fresh.sqlite3'
        storage.init()
        storage.demo(True)
        with storage.connection() as db:
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or db.execute('PRAGMA foreign_key_check').fetchall():
                raise RuntimeError('Проверка БД не пройдена')
        if target.exists():
            backup=target.with_name(datetime.now().strftime('backup-%Y%m%d-%H%M%S-%f.sqlite3'))
            shutil.copy2(target,backup)
            print('Предыдущая копия:',backup)
        os.replace(storage.DB,target)
        print('Учебная база готова:',target)


if __name__=='__main__':
    rebuild()
