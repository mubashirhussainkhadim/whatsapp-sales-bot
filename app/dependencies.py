from __future__ import annotations

from fastapi import Request

from .repositories import RepositoryBundle
from .services.bot import BotService


def get_bot_service(request: Request) -> BotService:
    return request.app.state.bot_service


def get_repositories(request: Request) -> RepositoryBundle:
    return request.app.state.repositories

