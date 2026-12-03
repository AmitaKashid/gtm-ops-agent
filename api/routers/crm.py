"""
CRM Hygiene Router

FastAPI router exposing CRM Hygiene Agent
as a REST endpoint.

Called by:
- n8n scheduler every morning at 9am
- Dashboard when running manual scan
- Testing manually via curl

"""

import logging
import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, field_validator
from typing import Optional, List, Dict
from agents.crm_hygiene.graph import crm_hygiene_graph
from agents.crm_hygiene.nodes.analyze_deals import (
    STALE_DAYS_THRESHOLD, STUCK_DAYS_THRESHOLD,
    calculate_days_inactive, calculate_days_in_stage,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/crm",
    tags=["CRM Hygiene"]
)


class DealInput(BaseModel):
    """
    Single deal from CRM system.
    In production comes from HubSpot API.
    For testing provide realistic fake data.
    """
    deal_id: str
    deal_name: str
    company: str
    owner: str
    stage: Optional[str] = None
    deal_value: Optional[float] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    last_contact_date: Optional[str] = None
    stage_changed_date: Optional[str] = None


class CRMRequest(BaseModel):
    """
    Request body containing all deals to scan.
    """
    deals: List[DealInput]
    scan_date: Optional[str] = None

    @field_validator("deals")
    @classmethod
    def validate_deals(cls, deals):
        ids = [deal.deal_id for deal in deals]
        if any(not deal.deal_id.strip() or not deal.deal_name.strip() for deal in deals):
            raise ValueError("Every deal needs an ID and a name")
        if len(set(ids)) != len(ids):
            raise ValueError("Deal IDs must be unique")
        return deals

    @field_validator("scan_date")
    @classmethod
    def validate_scan_date(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            try:
                parsed = datetime.strptime(value, "%Y-%m-%d")
                if parsed.strftime("%Y-%m-%d") != value:
                    raise ValueError
            except ValueError:
                raise ValueError("scan_date must be a valid YYYY-MM-DD date")
        return value


class CRMResponse(BaseModel):
    """
    Agent result with all alerts and notifications.
    """
    request_id: str
    scan_date: Optional[str] = None
    total_deals_count: Optional[int] = None
    healthy_deals_count: Optional[int] = None
    problematic_deals_count: Optional[int] = None
    total_alerts_count: Optional[int] = None
    high_priority_count: Optional[int] = None
    medium_priority_count: Optional[int] = None
    low_priority_count: Optional[int] = None
    owner_notifications: Optional[Dict] = None
    scan_summary: Optional[str] = None
    deal_reviews: Optional[List[Dict]] = None
    rule_thresholds: Optional[Dict] = None
    error: Optional[str] = None
    completed: Optional[bool] = None


@router.post("/analyze", response_model=CRMResponse)
async def analyze_crm(request: CRMRequest):
    """
    Run CRM hygiene scan on provided deals.

    Flow:
    1. Generate unique request ID
    2. Convert deals to raw format
    3. Run agent graph
    4. Return alerts grouped by owner
    """

    request_id = str(uuid.uuid4())[:8]

    logger.info(
        f"[{request_id}] "
        f"CRM scan started — "
        f"{len(request.deals)} deals"
    )

    raw_deals = [
        deal.model_dump() for deal in request.deals
    ]

    initial_state = {
        "raw_deals": raw_deals,
        "scan_date": request.scan_date,
        "request_id": request_id,
        "error": None,
        "completed": False
    }

    try:
        result = await crm_hygiene_graph.ainvoke(
            initial_state
        )

        logger.info(
            f"[{request_id}] "
            f"CRM scan complete — "
            f"alerts={result.get('total_alerts_count')}"
        )

        review_items = None
        if result.get("completed") and result.get("scan_date"):
            reference = datetime.strptime(result["scan_date"], "%Y-%m-%d").date()
            alerts = result.get("alerts") or []
            review_items = [
                {"deal": deal,
                 "days_since_contact": calculate_days_inactive(deal.get("last_contact_date"), reference),
                 "days_in_stage": calculate_days_in_stage(deal.get("stage_changed_date"), reference),
                 "alerts": [alert for alert in alerts if alert.get("deal_id") == deal.get("deal_id")]}
                for deal in result.get("raw_deals", [])
            ]
        return CRMResponse(
            request_id=request_id,
            scan_date=result.get("scan_date"),
            total_deals_count=result.get(
                "total_deals_count"
            ),
            healthy_deals_count=result.get(
                "healthy_deals_count"
            ),
            problematic_deals_count=result.get(
                "problematic_deals_count"
            ),
            total_alerts_count=result.get(
                "total_alerts_count"
            ),
            high_priority_count=result.get(
                "high_priority_count"
            ),
            medium_priority_count=result.get(
                "medium_priority_count"
            ),
            low_priority_count=result.get(
                "low_priority_count"
            ),
            owner_notifications=result.get(
                "owner_notifications"
            ),
            scan_summary=result.get("scan_summary"),
            deal_reviews=review_items,
            rule_thresholds={"stale_days": STALE_DAYS_THRESHOLD, "stuck_days": STUCK_DAYS_THRESHOLD},
            error=result.get("error"),
            completed=result.get("completed")
        )

    except Exception as e:
        logger.error(
            f"[{request_id}] "
            f"CRM scan failed — {str(e)}"
        )
        raise HTTPException(
            status_code=500,
            detail=f"Agent failed: {str(e)}"
        )
