from apps.accounts.models import AccountAuditLog


def record_account_action(
    *,
    actor,
    target_user,
    action: str,
    summary: str,
    request=None,
) -> AccountAuditLog:
    ip_address = None
    if request is not None:
        ip_address = request.META.get("REMOTE_ADDR")

    return AccountAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        target_user=target_user,
        action=action,
        summary=summary[:255],
        ip_address=ip_address,
    )
