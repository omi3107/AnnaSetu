"""Monthly AWS Budget with email alerts (D110). Alerts only: the hard stop is the
backend's daily caps (config/spend_limits_v1.json)."""

from aws_cdk import Stack
from aws_cdk import aws_budgets as budgets
from constructs import Construct

from annasetu_infra.settings import Settings

ALERT_AT = ((50, "ACTUAL"), (80, "ACTUAL"), (100, "ACTUAL"), (100, "FORECASTED"))


class CostStack(Stack):
    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        settings: Settings,
        limit_usd: float,
        alert_email: str | None,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        subscribers = (
            [budgets.CfnBudget.SubscriberProperty(subscription_type="EMAIL", address=alert_email)]
            if alert_email
            else []
        )
        budgets.CfnBudget(
            self,
            "MonthlyBudget",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_name=f"{settings.prefix}-monthly",
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=limit_usd, unit="USD"),
                # Credits would hide real usage; alert on spend before credits are applied.
                cost_types=budgets.CfnBudget.CostTypesProperty(include_credit=False),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        comparison_operator="GREATER_THAN",
                        notification_type=kind,
                        threshold=pct,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=subscribers,
                )
                for pct, kind in ALERT_AT
            ]
            if subscribers
            else None,
        )
