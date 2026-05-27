"""Authentication endpoints."""

import uuid
import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from authlib.integrations.starlette_client import OAuth
import structlog

from app.db.database import get_db
from app.db.models import User, Organization, OrganizationMember, RefreshToken, UserRole
from app.core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, hash_token
)
from app.core.config import settings
from app.schemas import (
    RegisterRequest, LoginRequest, TokenResponse,
    RefreshRequest, GoogleOAuthRequest
)
from app.api.deps import get_current_user
import re

router = APIRouter(prefix="/auth", tags=["auth"])
logger = structlog.get_logger()

# ─── Google OAuth setup ───────────────────────────────────────────────────────
oauth = OAuth()
oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text[:50]


async def _create_tokens(user: User, db: AsyncSession) -> TokenResponse:
    access_token = create_access_token(str(user.id))
    raw_refresh, hashed_refresh = create_refresh_token()

    rt = RefreshToken(
        user_id=user.id,
        token_hash=hashed_refresh,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(rt)
    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register new user + create their organization."""
    # Check existing user
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Create user
    user = User(
        email=body.email,
        full_name=body.full_name,
        hashed_password=hash_password(body.password),
        is_verified=False,
    )
    db.add(user)
    await db.flush()

    # Create organization
    base_slug = slugify(body.org_name)
    # Ensure unique slug
    existing_slug = await db.execute(
        select(Organization).where(Organization.slug == base_slug)
    )
    slug = base_slug if not existing_slug.scalar_one_or_none() else f"{base_slug}-{str(user.id)[:8]}"

    org = Organization(name=body.org_name, slug=slug)
    db.add(org)
    await db.flush()

    # Add user as owner
    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role=UserRole.OWNER,
    )
    db.add(member)
    await db.commit()

    logger.info("New user registered", user_id=str(user.id), org_id=str(org.id))
    return await _create_tokens(user, db)


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not user.hashed_password:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not verify_password(body.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=400, detail="Account deactivated")

    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    return await _create_tokens(user, db)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    hashed = hash_token(body.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(
            RefreshToken.token_hash == hashed,
            RefreshToken.revoked == False,
        )
    )
    rt = result.scalar_one_or_none()

    if not rt or rt.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    # Rotate token
    rt.revoked = True
    await db.flush()

    result = await db.execute(select(User).where(User.id == rt.user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return await _create_tokens(user, db)


@router.post("/logout")
async def logout(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    hashed = hash_token(body.refresh_token)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == hashed)
    )
    rt = result.scalar_one_or_none()
    if rt:
        rt.revoked = True
        await db.commit()
    return {"success": True}


@router.get("/google")
async def google_oauth_redirect(request: Request):
    """Redirect to Google OAuth consent screen."""
    redirect_uri = settings.GOOGLE_REDIRECT_URI
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/google/callback")
async def google_oauth_callback(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle Google OAuth callback."""
    try:
        token = await oauth.google.authorize_access_token(request)
        userinfo = token.get("userinfo") or await oauth.google.userinfo(token=token)

        google_id = userinfo["sub"]
        email = userinfo["email"]
        full_name = userinfo.get("name")
        avatar_url = userinfo.get("picture")

        # Find or create user
        result = await db.execute(select(User).where(User.google_id == google_id))
        user = result.scalar_one_or_none()

        if not user:
            # Check by email
            result = await db.execute(select(User).where(User.email == email))
            user = result.scalar_one_or_none()

        if not user:
            # Create new user + org
            user = User(
                email=email,
                full_name=full_name,
                avatar_url=avatar_url,
                google_id=google_id,
                is_verified=True,
            )
            db.add(user)
            await db.flush()

            base_slug = slugify(full_name or email.split("@")[0])
            existing_slug = await db.execute(
                select(Organization).where(Organization.slug == base_slug)
            )
            slug = base_slug if not existing_slug.scalar_one_or_none() else f"{base_slug}-{str(user.id)[:8]}"
            org = Organization(name=f"{full_name or email}'s Workspace", slug=slug)
            db.add(org)
            await db.flush()

            member = OrganizationMember(
                organization_id=org.id, user_id=user.id, role=UserRole.OWNER
            )
            db.add(member)
        else:
            user.google_id = google_id
            user.avatar_url = avatar_url or user.avatar_url
            user.is_verified = True

        user.last_login_at = datetime.now(timezone.utc)
        # Store Google tokens (in prod: encrypt these)
        user.google_access_token = token.get("access_token")
        user.google_refresh_token = token.get("refresh_token")
        await db.commit()

        tokens = await _create_tokens(user, db)

        # Redirect to frontend with tokens
        frontend_url = settings.ALLOWED_ORIGINS.split(",")[0]
        return RedirectResponse(
            url=f"{frontend_url}/auth/callback?access_token={tokens.access_token}&refresh_token={tokens.refresh_token}"
        )

    except Exception as e:
        logger.error("Google OAuth error", error=str(e))
        raise HTTPException(status_code=400, detail=f"OAuth failed: {str(e)}")


@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "avatar_url": current_user.avatar_url,
        "timezone": current_user.timezone,
        "is_verified": current_user.is_verified,
        "created_at": current_user.created_at.isoformat(),
    }
