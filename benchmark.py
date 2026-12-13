"""Small repeatable HTTP benchmark. Run only on a local test instance."""
import concurrent.futures as cf
import json, math, os, time
from urllib.request import Request,urlopen


def call(action,body):
    url='http://127.0.0.1:'+os.getenv('PORT','8765')+'/api/'+action
    req=Request(url,json.dumps(body).encode(),{'Content-Type':'application/json'})
    with urlopen(req,timeout=15) as result:
        return json.load(result)


def run():
    data=call('start',{})
    good=True
    for n in (4,6,7):
        start=time.monotonic()
        def request(i):
            time.sleep(max(0,start+i/10-time.monotonic()))
            t=time.monotonic()
            body=dict(groups=data['groups'][:n],budget=350,version=data['version'])
            response=call('plan',body)
            if not response['variants']:
                raise ValueError('Подбор не вернул вариантов')
            return time.monotonic()-t
        with cf.ThreadPoolExecutor(32) as pool:
            durations=sorted(pool.map(request,range(50)))
        p95=durations[math.ceil(.95*len(durations))-1]
        good=good and p95<=2
        print(f'{n} категорий, 10 запросов/с, n=50, p95={p95:.4f} c, max={max(durations):.4f} с, свыше 2 с — {sum(t>2 for t in durations)}',flush=True)
    return good


if __name__=='__main__':
    raise SystemExit(0 if run() else 1)
