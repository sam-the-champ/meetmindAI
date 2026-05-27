"""
MeetMind Billing Service
Handles Stripe subscriptions, webhooks, and usage metering.
"""

from typing import Optional, Dict, Any
import structlog

from app.core.config import settings

logger = structlog.get_logger()


class BillingService:

    TIER_FEATURES = {
        "free": {
            "meeting_minutes": 300,
            "max_meetings": 10,
            "ai_chat": False,
            "cross_meeting_search": False,
            "automations": False,
            "integrations": [],
            "team_members": 1,
            "data_retention_days": 30,
        },
        "pro": {
            "meeting_minutes": 6000,
            "max_meetings": 200,
            "ai_chat": True,
            "cross_meeting_search": True,
            "automations": True,
            "integrations": ["slack", "jira", "notion", "github"],
            "team_members": 10,
            "data_retention_days": 365,
        },
        "enterprise": {
            "meeting_minutes": -1,
            "max_meetings": -1,
            "ai_chat": True,
            "cross_meeting_search": True,
            "automations": True,
            "integrations": ["slack", "jira", "notion", "github", "custom"],
            "team_members": -1,
            "data_retention_days": -1,
        },
    }

    def get_stripe_client(self):
        # REQUIRES: STRIPE_SECRET_KEY
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
        return stripe

    async def create_customer(self, user_email: str, user_name: str, org_id: str) -> str:
        """Create a Stripe customer for an organization."""
        if not settings.STRIPE_SECRET_KEY:
            logger.warning("Stripe not configured")
            return ""
        try:
            stripe = self.get_stripe_client()
            customer = stripe.Customer.create(
                email=user_email,
                name=user_name,
                metadata={"org_id": org_id},
            )
            return customer.id
        except Exception as e:
            logger.error("Stripe customer creation failed", error=str(e))
            return ""

    async def create_checkout_session(
        self,
        org_id: str,
        stripe_customer_id: str,
        tier: str,
        success_url: str,
        cancel_url: str,
    ) -> str:
        """Create Stripe Checkout session for subscription."""
        if not settings.STRIPE_SECRET_KEY:
            return ""
        try:
            stripe = self.get_stripe_client()
            price_id = (
                settings.STRIPE_PRO_PRICE_ID
                if tier == "pro"
                else settings.STRIPE_ENTERPRISE_PRICE_ID
            )
            session = stripe.checkout.Session.create(
                customer=stripe_customer_id,
                payment_method_types=["card"],
                line_items=[{"price": price_id, "quantity": 1}],
                mode="subscription",
                success_url=success_url,
                cancel_url=cancel_url,
                metadata={"org_id": org_id},
                subscription_data={"trial_period_days": 14},
            )
            return session.url
        except Exception as e:
            logger.error("Checkout session failed", error=str(e))
            raise

    async def create_billing_portal_session(
        self, stripe_customer_id: str, return_url: str
    ) -> str:
        """Open Stripe billing portal for subscription management."""
        if not settings.STRIPE_SECRET_KEY:
            return ""
        try:
            stripe = self.get_stripe_client()
            session = stripe.billing_portal.Session.create(
                customer=stripe_customer_id,
                return_url=return_url,
            )
            return session.url
        except Exception as e:
            logger.error("Billing portal failed", error=str(e))
            raise

    async def handle_webhook(self, payload: bytes, sig_header: str) -> Dict[str, Any]:
        """Process Stripe webhook events."""
        if not settings.STRIPE_WEBHOOK_SECRET:
            return {}
        try:
            import stripe
            stripe.api_key = settings.STRIPE_SECRET_KEY
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
            return {"event_type": event["type"], "data": event["data"]["object"]}
        except Exception as e:
            logger.error("Webhook processing failed", error=str(e))
            raise

    def get_tier_features(self, tier: str) -> Dict[str, Any]:
        return self.TIER_FEATURES.get(tier, self.TIER_FEATURES["free"])

    def check_quota(self, org, resource: str) -> tuple[bool, str]:
        """Check if org has quota remaining. Returns (allowed, reason)."""
        features = self.get_tier_features(org.subscription_tier)

        if resource == "meeting":
            max_m = features["max_meetings"]
            if max_m != -1 and org.meeting_minutes_used >= max_m:
                return False, f"Meeting limit reached for {org.subscription_tier} plan"

        if resource == "ai_chat":
            if not features["ai_chat"]:
                return False, "AI Chat requires Pro or Enterprise plan"

        return True, ""


billing_service = BillingService()
