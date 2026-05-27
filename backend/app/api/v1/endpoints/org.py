"""Billing, organization, and workspace endpoints."""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from app.db.database import get_db
from app.db.models import Organization, OrganizationMember, Workspace, AutomationRule
from app.schemas import (
    OrgOut, OrgUpdateRequest, InviteMemberRequest,
    CheckoutRequest, CheckoutResponse,
    WorkspaceOut, WorkspaceCreateRequest,
    AutomationRuleRequest, AutomationRuleOut,
    SuccessResponse,
)
from app.api.deps import get_current_org, require_org_admin, require_org_owner
from app.services.billing.stripe_service import billing_service
from app.core.config import settings

router = APIRouter(tags=["org"])
logger = structlog.get_logger()


# ─── Organization ─────────────────────────────────────────────────────────────

@router.get("/org", response_model=OrgOut)
async def get_org(ctx=Depends(get_current_org)):
    user, org, member = ctx
    return org


@router.patch("/org", response_model=OrgOut)
async def update_org(
    body: OrgUpdateRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_admin),
):
    user, org, member = ctx
    if body.name:
        org.name = body.name
    if body.domain is not None:
        org.domain = body.domain
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/org/members")
async def list_members(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(OrganizationMember).where(OrganizationMember.organization_id == org.id)
    )
    members = result.scalars().all()
    return [
        {
            "id": str(m.id),
            "user_id": str(m.user_id),
            "role": m.role,
            "joined_at": m.joined_at.isoformat(),
        }
        for m in members
    ]


# ─── Workspaces ───────────────────────────────────────────────────────────────

@router.get("/workspaces", response_model=List[WorkspaceOut])
async def list_workspaces(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(Workspace).where(Workspace.organization_id == org.id)
    )
    return result.scalars().all()


@router.post("/workspaces", response_model=WorkspaceOut, status_code=201)
async def create_workspace(
    body: WorkspaceCreateRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    ws = Workspace(
        organization_id=org.id,
        name=body.name,
        description=body.description,
        color=body.color,
    )
    db.add(ws)
    await db.commit()
    await db.refresh(ws)
    return ws


@router.delete("/workspaces/{workspace_id}", status_code=204)
async def delete_workspace(
    workspace_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_admin),
):
    user, org, member = ctx
    result = await db.execute(
        select(Workspace).where(
            Workspace.id == workspace_id, Workspace.organization_id == org.id
        )
    )
    ws = result.scalar_one_or_none()
    if not ws:
        raise HTTPException(status_code=404)
    if ws.is_default:
        raise HTTPException(status_code=400, detail="Cannot delete default workspace")
    await db.delete(ws)
    await db.commit()


# ─── Automation Rules ─────────────────────────────────────────────────────────

@router.get("/automations", response_model=List[AutomationRuleOut])
async def list_automations(
    db: AsyncSession = Depends(get_db),
    ctx=Depends(get_current_org),
):
    user, org, member = ctx
    result = await db.execute(
        select(AutomationRule).where(AutomationRule.organization_id == org.id)
    )
    return result.scalars().all()


@router.post("/automations", response_model=AutomationRuleOut, status_code=201)
async def create_automation(
    body: AutomationRuleRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_admin),
):
    user, org, member = ctx
    rule = AutomationRule(
        organization_id=org.id,
        name=body.name,
        description=body.description,
        trigger=body.trigger,
        conditions=body.conditions,
        actions=body.actions,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.patch("/automations/{rule_id}", response_model=AutomationRuleOut)
async def update_automation(
    rule_id: uuid.UUID,
    body: AutomationRuleRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_admin),
):
    user, org, member = ctx
    result = await db.execute(
        select(AutomationRule).where(
            AutomationRule.id == rule_id, AutomationRule.organization_id == org.id
        )
    )
    rule = result.scalar_one_or_none()
    if not rule:
        raise HTTPException(status_code=404)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(rule, k, v)
    await db.commit()
    await db.refresh(rule)
    return rule


@router.delete("/automations/{rule_id}", status_code=204)
async def delete_automation(
    rule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_admin),
):
    user, org, member = ctx
    result = await db.execute(
        select(AutomationRule).where(
            AutomationRule.id == rule_id, AutomationRule.organization_id == org.id
        )
    )
    rule = result.scalar_one_or_none()
    if rule:
        await db.delete(rule)
        await db.commit()


# ─── Billing ──────────────────────────────────────────────────────────────────

@router.post("/billing/checkout", response_model=CheckoutResponse)
async def create_checkout(
    body: CheckoutRequest,
    db: AsyncSession = Depends(get_db),
    ctx=Depends(require_org_owner),
):
    user, org, member = ctx

    if not org.stripe_customer_id:
        customer_id = await billing_service.create_customer(
            user.email, user.full_name or user.email, str(org.id)
        )
        org.stripe_customer_id = customer_id
        await db.commit()

    url = await billing_service.create_checkout_session(
        org_id=str(org.id),
        stripe_customer_id=org.stripe_customer_id,
        tier=body.tier,
        success_url=body.success_url,
        cancel_url=body.cancel_url,
    )
    return CheckoutResponse(checkout_url=url)


@router.post("/billing/portal")
async def billing_portal(
    return_url: str,
    ctx=Depends(require_org_owner),
):
    user, org, member = ctx
    if not org.stripe_customer_id:
        raise HTTPException(status_code=400, detail="No billing account found")
    url = await billing_service.create_billing_portal_session(
        org.stripe_customer_id, return_url
    )
    return {"portal_url": url}


@router.post("/billing/webhook")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Handle Stripe webhook events."""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        event = await billing_service.handle_webhook(payload, sig_header)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    event_type = event.get("event_type")
    data = event.get("data", {})

    if event_type == "customer.subscription.updated":
        org_id = data.get("metadata", {}).get("org_id")
        if org_id:
            result = await db.execute(
                select(Organization).where(Organization.id == uuid.UUID(org_id))
            )
            org = result.scalar_one_or_none()
            if org:
                status_map = {
                    "active": "active",
                    "canceled": "canceled",
                    "past_due": "past_due",
                    "trialing": "trialing",
                }
                sub_status = data.get("status", "active")
                org.subscription_status = status_map.get(sub_status, "active")
                # Determine tier from price
                items = data.get("items", {}).get("data", [])
                if items:
                    price_id = items[0].get("price", {}).get("id")
                    if price_id == settings.STRIPE_PRO_PRICE_ID:
                        org.subscription_tier = "pro"
                    elif price_id == settings.STRIPE_ENTERPRISE_PRICE_ID:
                        org.subscription_tier = "enterprise"
                await db.commit()

    elif event_type == "customer.subscription.deleted":
        org_id = data.get("metadata", {}).get("org_id")
        if org_id:
            result = await db.execute(
                select(Organization).where(Organization.id == uuid.UUID(org_id))
            )
            org = result.scalar_one_or_none()
            if org:
                org.subscription_tier = "free"
                org.subscription_status = "canceled"
                await db.commit()

    return {"received": True}


@router.get("/billing/features")
async def get_billing_features(ctx=Depends(get_current_org)):
    user, org, member = ctx
    features = billing_service.get_tier_features(org.subscription_tier)
    return {
        "tier": org.subscription_tier,
        "status": org.subscription_status,
        "features": features,
        "usage": {
            "meeting_minutes_used": org.meeting_minutes_used,
            "meeting_minutes_limit": features["meeting_minutes"],
        },
    }
