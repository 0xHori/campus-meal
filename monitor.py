"""Record one availability sample per minute during Moscow teaching hours."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import time, csv
from benchmark import call

def sample():
    now=datetime.now(timezone(timedelta(hours=3)))
    if now.weekday()==6 or not 8<=now.hour<20:
        return
    try:
        ok=bool(call('version',{}).get('version'))
    except Exception:
        ok=False
    path=Path(__file__).parent/'data'/'availability.csv'
    path.parent.mkdir(exist_ok=True)
    with path.open('a',encoding='utf8',newline='') as f:
        csv.writer(f).writerow([now.isoformat(timespec='seconds'),int(ok)])
    print(now.isoformat(timespec='seconds'), 'OK' if ok else 'DOWN',flush=True)

if __name__=='__main__':
    while True:
        sample()
        time.sleep(60-time.time()%60)
