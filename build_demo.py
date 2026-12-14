"""Generate the standalone guest page without reading account data."""
import json

from core import TAGS, GROUPS
from storage import ROOT

web = ROOT/'web'
def read(filename):
    return (web/filename).read_text(encoding='utf-8')

from core import DEALS,LUNCH_PERCENT
from storage import load
snapshot=json.dumps(dict(lunchPercent=LUNCH_PERCENT,tags=TAGS,groups=GROUPS,deals=DEALS,version='standalone',
                        menu=[d for d in load(ROOT/'dishes.csv') if d['available']]),ensure_ascii=False)
js = read('app.js')
js = js[:js.index('async function api')]+'const snapshot='+snapshot.replace('<',r'\u003c')+'\n'+read('offline.js')+js[js.index('function note'):]
js = js.replace("data.login||'Войти'","'Гость'").replace('Подбор доступен без регистрации. Войдите, чтобы сохранить настройки и историю.', 'Гостевой режим. Для сохранения профиля и истории запустите сервер.')
js = js[:js.index('function account(')]+"""function account(){
  popup('Гостевой режим','Подбор работает без интернета. Для регистрации и истории закройте демо и запустите start.bat или server.py.')
}
start()
"""
html = read('index.html').replace('<link rel="stylesheet" href="style.css">','<style>'+read('style.css')+'</style>')
html = html.replace('<script defer src="app.js"></script>','').replace('</body>','<script>'+js+'</script></body>')
import base64
svg = base64.b64encode((web/'tray.svg').read_bytes()).decode()
fav = base64.b64encode((web/'favicon.svg').read_bytes()).decode()
html = html.replace('src="tray.svg"', 'src="data:image/svg+xml;base64,'+svg+'"')
html = html.replace('<link rel="icon" type="image/svg+xml" href="favicon.svg">', '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,'+fav+'">')
(ROOT/'DEMO.html').write_text(html,encoding='utf-8')
