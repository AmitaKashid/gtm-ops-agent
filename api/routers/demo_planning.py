"""Bounded, side-effect-free public planning and comparison workflows."""
from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix='/demo', tags=['Public demo'])


class Snapshot(BaseModel):
    features: list[str] = Field(default_factory=list, max_length=30)
    monthly_price_eur: float | None = Field(default=None, ge=0, le=1_000_000, allow_inf_nan=False)


class CompareRequest(BaseModel):
    before: Snapshot
    after: Snapshot


def unique_features(features):
    result = {}
    for value in features:
        value = value.strip()
        if len(value) > 160:
            raise ValueError('Feature text must be at most 160 characters')
        if value:
            result.setdefault(value.casefold(), value)
    return result


@router.post('/competitor-compare')
def compare_snapshots(request: CompareRequest):
    from fastapi import HTTPException
    try:
        before, after = unique_features(request.before.features), unique_features(request.after.features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    old, new = request.before.monthly_price_eur, request.after.monthly_price_eur
    delta = round(new - old, 2) if old is not None and new is not None else None
    percent = round(delta * 100 / old, 2) if delta is not None and old != 0 else None
    return {'added_features':[v for k,v in after.items() if k not in before],
            'removed_features':[v for k,v in before.items() if k not in after],
            'unchanged_features':[v for k,v in after.items() if k in before],
            'before_price_eur':old, 'after_price_eur':new, 'price_change_eur':delta, 'price_change_percent':percent,
            'note':'Comparison of visitor-supplied snapshots. No external website was accessed or independently verified.'}


Role = Literal['sales', 'engineering', 'design', 'operations']
System = Literal['email', 'calendar', 'crm', 'code', 'design']
ROLE_SYSTEMS = {'sales': {'email','calendar','crm'}, 'engineering': {'email','calendar','code'},
                'design': {'email','calendar','design'}, 'operations': {'email','calendar'}}
SYSTEM_OWNERS = {'email':'IT','calendar':'IT','crm':'CRM owner','code':'Engineering owner','design':'Design owner'}


class OnboardingPlanRequest(BaseModel):
    role: Role
    requested_systems: list[System] = Field(default_factory=list, max_length=5)


@router.post('/onboarding-plan')
def plan_onboarding(request: OnboardingPlanRequest):
    systems = list(dict.fromkeys(request.requested_systems))
    defaults = ROLE_SYSTEMS[request.role]
    return {'role':request.role,
            'recommendations': [{'system':system, 'status':'review_required',
                'reason':'Included in the example role baseline.' if system in defaults else 'Outside the example role baseline; justify business need.',
                'approver':SYSTEM_OWNERS[system]} for system in systems],
            'baseline_not_requested':sorted(defaults - set(systems)),
            'note':'Planning only: no accounts created, approvals sent, or access granted.'}
