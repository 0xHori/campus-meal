"""Read-only application checks for the currently deployed local menu."""
from benchmark import call
from urllib.request import urlopen
import os


def verify():
    data=call('start',{})
    if not data['menu'] or not data['version']:
        raise SystemExit('Каталог пуст')
    dish=next((x for x in data['menu'] if x['kcal'] is not None and x['price']<=10000),None)
    if not dish:
        raise SystemExit('Нет доступных позиций для проверки')
    body=dict(version=data['version'],groups=[dish['category']],budget=max(1,dish['price']))
    result=call('plan',body)
    order=call('tray',dict(body,ids=result['variants'][0]))
    if order['total'][0]>body['budget']:
        raise SystemExit('Превышен бюджет')
    endpoint=os.getenv('REF_URL','http://127.0.0.1:8766/lookup')
    with urlopen(endpoint.rsplit('/',1)[0]+'/health',timeout=6) as response:
        if response.read()!=b'ok':
            raise SystemExit('Справочник недоступен')
    print('HTTP, каталог, подбор, поднос, справочник — OK')


if __name__=='__main__':
    verify()
