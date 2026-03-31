from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import get_settings
from app.database import Database
from app.repository import Repository
from app.routers.api import router as api_router
from app.routers.pages import router as pages_router
from app.services.google_calendar import GoogleCalendarService
from app.services.mission import MorningMissionService
from app.services.notifications import NotificationService

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    database = Database(settings.database_path)
    database.initialize()

    repository = Repository(database)
    repository.bootstrap(settings.app_default_timezone)

    google_service = GoogleCalendarService(settings)
    notification_service = NotificationService(settings)
    notification_service.initialize()
    mission_service = MorningMissionService(repository, google_service, notification_service)

    app.state.settings = settings
    app.state.repository = repository
    app.state.google_service = google_service
    app.state.notification_service = notification_service
    app.state.mission_service = mission_service
    app.state.templates = Jinja2Templates(directory="app/templates")
    app.state.oauth_states = set()
    yield


app = FastAPI(title="Morning Mission", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(pages_router)
app.include_router(api_router)
