from fastapi import FastAPI, Header
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from typing import Literal
from api import dispatch
from storage import init, ROOT

import admin
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    init()
    admin.start_timer()
    yield

app = FastAPI(title='CampusMeal',version='3.1',lifespan=lifespan)


@app.post('/api/admin/import')
def update_menu(payload:dict,x_menu_token:str=Header(default='')):
    if not admin.authorized(x_menu_token):
        return JSONResponse({'error':'Нет доступа к загрузке меню'},status_code=403)
    try:
        return admin.update(payload.get('csv'))
    except ValueError as exc:
        return JSONResponse({'error':str(exc)},status_code=400)



@app.post('/api/{action}')
def process(action: Literal['start','version','nutrition','plan','tray','register','login','save','confirm','manual','logout'],
            payload: dict, x_session: str = Header(default='')):
    try:
        return dispatch(action,payload,x_session)
    except ValueError as exc:
        return JSONResponse({'error':str(exc)},status_code=400)


app.mount('/',StaticFiles(directory=str(ROOT/'web'),html=True),name='web')
