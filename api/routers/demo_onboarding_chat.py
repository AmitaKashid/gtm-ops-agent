"""Public, fictional-only onboarding conversation and simulation."""
import asyncio
import logging
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from agents.onboarding_conversation.planner import Role, System, create_plan, simulate_plan

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/demo', tags=['Public demo'])


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    messages: list[str] = Field(min_length=1, max_length=6)


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Role
    systems: list[System] = Field(min_length=1, max_length=5)
    confirmation: Literal['simulate']


@router.post('/onboarding-chat')
async def onboarding_chat(request: ChatRequest):
    if any(not msg.strip() or len(msg) > 1000 for msg in request.messages):
        raise HTTPException(422, 'Messages must contain 1 to 1000 characters each.')
    try:
        return await create_plan(request.messages)
    except (Exception, asyncio.TimeoutError) as exc:
        logger.warning('Onboarding demo model unavailable or invalid (%s)', type(exc).__name__)
        raise HTTPException(503, 'Onboarding analysis is temporarily unavailable; please try again.') from None


@router.post('/onboarding-simulate')
def onboarding_simulate(request: SimulationRequest):
    return simulate_plan(request.role, request.systems)
