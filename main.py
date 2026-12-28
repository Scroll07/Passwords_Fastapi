from fastapi import FastAPI
from contextlib import asynccontextmanager


from backend.core.database import async_engine, async_session
from backend.core.settings import get_settings
from backend.dao.role_dao import RoleDAO
from backend.dao.userDao import UserDao
from backend.metrics.middleware import logging_for_metrics

from backend.routers.api.users import api_users
from backend.routers.api.vaults import api_vaults
from backend.metrics.router import metrics
from backend.routers.web.users import web_users
from backend.routers.web.vaults import web_vaults
from backend.routers.web.passwords import web_passwords


s = get_settings()

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with async_session() as session:    
        roles_dao = RoleDAO(session=session)
        user_dao = UserDao(session=session)
        
        roles = await roles_dao.initialize_roles()
        await user_dao.initialize_admins()
        
        
        await session.commit()
    
    
    yield

    await async_engine.dispose()


app = FastAPI(
    lifespan=lifespan,
    docs_url=None if s.APP_MODE == "production" else "/api/docs",
    redoc_url=None if s.APP_MODE == "production" else "/api/redoc",
    openapi_url=None if s.APP_MODE == "production" else "/api/openapi.json"
)

app.middleware("http")(logging_for_metrics)



# app.mount(path="/static", app=StaticFiles(directory="static"), name="static")


app.include_router(api_users, tags=["USERS", "API"], prefix="/api")
app.include_router(api_vaults, tags=["API", "VAULTS"], prefix="/api")

app.include_router(metrics, tags=["METRICS"])

app.include_router(web_users, tags=["USERS", "WEB"], prefix="/web")
app.include_router(web_vaults, tags=["VAULTS", "WEB"], prefix="/web")
app.include_router(web_passwords, tags=["PASSWORDS", "WEB"], prefix="/web")
