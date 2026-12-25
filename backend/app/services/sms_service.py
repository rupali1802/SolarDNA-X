"""
Real-time SMS alert notification service with cooldown-based deduplication.

Recipient Resolution:
  Collects mobile numbers from registered active User accounts (`users.phone_number`,
  e.g. Admin / Operator accounts) plus any additional number configured in
  `sms_settings.mobile_number`, deduplicated so each recipient gets at most one
  alert per cooldown window.

Providers:
  - "twilio"     : Real SMS via Twilio REST API (TWILIO_* env vars)
  - "fast2sms"   : Real SMS via Fast2SMS API (FAST2SMS_API_KEY env var)
  - "webhook"    : Real SMS via HTTP POST webhook (SMS_WEBHOOK_URL env var)
  - "simulation" : Safe local dispatch log when no external gateway is configured
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

import httpx
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.alert import Alert
from app.models.panel import SolarPanel
from app.models.sms import SMSDeliveryStatus, SMSNotificationLog, SMSSettings
from app.models.user import User


def active_provider_info() -> Tuple[str, bool]:
    """Returns (provider_name, gateway_configured)."""
    mode = (settings.SMS_PROVIDER or "simulation").strip().lower()
    if mode == "twilio" and settings.TWILIO_ACCOUNT_SID and settings.TWILIO_AUTH_TOKEN and settings.TWILIO_FROM_NUMBER:
        return "twilio", True
    if mode == "fast2sms" and settings.FAST2SMS_API_KEY:
        return "fast2sms", True
    if mode == "webhook" and settings.SMS_WEBHOOK_URL:
        return "webhook", True
    return "simulation", False


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return _utc_now()
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def normalize_phone_number(raw: Optional[str]) -> str:
    cleaned = "".join(ch for ch in (raw or "").strip() if ch.isdigit() or ch == "+")
    if not cleaned:
        return ""
    digits = cleaned.lstrip("+")
    if not digits.isdigit() or not (10 <= len(digits) <= 15):
        raise ValueError("Enter a valid mobile number with 10 to 15 digits (e.g. +919876543210)")
    return cleaned


def get_or_create_sms_settings(db: Session) -> SMSSettings:
    cfg = db.query(SMSSettings).order_by(SMSSettings.id.asc()).first()
    if cfg is not None:
        return cfg

    default_number = ""
    if settings.SMS_DEFAULT_RECIPIENT:
        try:
            default_number = normalize_phone_number(settings.SMS_DEFAULT_RECIPIENT)
        except ValueError:
            default_number = ""

    cfg = SMSSettings(
        mobile_number=default_number,
        is_enabled=settings.SMS_ENABLED,
        notify_on_warning=settings.SMS_NOTIFY_ON_WARNING,
        notify_on_critical=settings.SMS_NOTIFY_ON_CRITICAL,
        warning_cooldown_minutes=settings.SMS_WARNING_COOLDOWN_MINUTES,
        critical_cooldown_minutes=settings.SMS_CRITICAL_COOLDOWN_MINUTES,
    )
    db.add(cfg)
    db.flush()
    return cfg


def get_registered_account_recipients(db: Session) -> List[Dict[str, Any]]:
    """Returns active user accounts that have a registered mobile number (ADMIN first)."""
    users = (
        db.query(User)
        .filter(User.is_active.is_(True), User.phone_number.isnot(None))
        .order_by(User.id.asc())
        .all()
    )
    items = []
    for u in users:
        phone = (u.phone_number or "").strip()
        if not phone:
            continue
        items.append({
            "user_id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role_name,
            "phone_number": phone,
        })
    items.sort(key=lambda r: (0 if r["role"] == "ADMIN" else 1, r["user_id"]))
    return items


def resolve_recipients(db: Session, cfg: SMSSettings) -> List[str]:
    """Deduplicated list of mobile numbers from active User accounts + SMSSettings."""
    seen = set()
    recipients: List[str] = []
    for acct in get_registered_account_recipients(db):
        num = acct["phone_number"]
        if num and num not in seen:
            seen.add(num)
            recipients.append(num)
    extra = (cfg.mobile_number or "").strip()
    if extra and extra not in seen:
        seen.add(extra)
        recipients.append(extra)
    return recipients


def format_sms_message(
    panel: Optional[SolarPanel],
    alert_type: str,
    severity: str,
    issue_detail: str,
    detected_at: Optional[datetime] = None,
) -> str:
    ts = _ensure_utc(detected_at).strftime("%Y-%m-%d %H:%M:%S UTC")
    if panel is not None:
        panel_ref = f"{panel.energy_dna_id} ({panel.name})"
    else:
        panel_ref = "Fleet / System"
    issue_label = alert_type.replace("_", " ").title()
    return f"[SolarDNA-X {severity} Alert] Panel: {panel_ref} | Issue: {issue_label} - {issue_detail} | Time: {ts}"


def _deliver_via_provider(recipient: str, message_body: str) -> Tuple[SMSDeliveryStatus, str, Optional[str], Optional[str]]:
    provider, configured = active_provider_info()
    if provider == "twilio" and configured:
        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
            resp = httpx.post(
                url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                data={
                    "To": recipient,
                    "From": settings.TWILIO_FROM_NUMBER,
                    "Body": message_body,
                },
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                sid = resp.json().get("sid") if resp.headers.get("content-type", "").startswith("application/json") else None
                return SMSDeliveryStatus.SENT, "twilio", sid, None
            return SMSDeliveryStatus.FAILED, "twilio", None, f"HTTP {resp.status_code}: {resp.text[:240]}"
        except Exception as exc:
            return SMSDeliveryStatus.FAILED, "twilio", None, str(exc)[:240]

    if provider == "fast2sms" and configured:
        try:
            digits = recipient.lstrip("+")
            if digits.startswith("91") and len(digits) == 12:
                digits = digits[2:]
            resp = httpx.post(
                "https://www.fast2sms.com/dev/bulkV2",
                headers={"authorization": settings.FAST2SMS_API_KEY, "Content-Type": "application/json"},
                json={"route": "q", "message": message_body, "language": "english", "numbers": digits},
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                if data.get("return", True):
                    req_id = data.get("request_id")
                    return SMSDeliveryStatus.SENT, "fast2sms", str(req_id) if req_id else None, None
                return SMSDeliveryStatus.FAILED, "fast2sms", None, str(data)[:240]
            return SMSDeliveryStatus.FAILED, "fast2sms", None, f"HTTP {resp.status_code}: {resp.text[:240]}"
        except Exception as exc:
            return SMSDeliveryStatus.FAILED, "fast2sms", None, str(exc)[:240]

    if provider == "webhook" and configured:
        try:
            headers = {"Content-Type": "application/json"}
            if settings.SMS_WEBHOOK_AUTH_HEADER:
                headers["Authorization"] = settings.SMS_WEBHOOK_AUTH_HEADER
            resp = httpx.post(
                settings.SMS_WEBHOOK_URL,
                json={"to": recipient, "message": message_body},
                headers=headers,
                timeout=8.0,
            )
            if 200 <= resp.status_code < 300:
                msg_id = None
                if resp.headers.get("content-type", "").startswith("application/json"):
                    msg_id = resp.json().get("id") or resp.json().get("message_id")
                return SMSDeliveryStatus.SENT, "webhook", str(msg_id) if msg_id else None, None
            return SMSDeliveryStatus.FAILED, "webhook", None, f"HTTP {resp.status_code}: {resp.text[:240]}"
        except Exception as exc:
            return SMSDeliveryStatus.FAILED, "webhook", None, str(exc)[:240]

    return SMSDeliveryStatus.SIMULATED, "simulation", f"sim-{uuid4().hex[:10]}", None


def _is_within_cooldown(db: Session, cooldown_key: str, cooldown_minutes: int, now: datetime) -> bool:
    if cooldown_minutes <= 0:
        return False
    cutoff = now - timedelta(minutes=cooldown_minutes)
    recent = (
        db.query(SMSNotificationLog)
        .filter(
            SMSNotificationLog.cooldown_key == cooldown_key,
            SMSNotificationLog.status.in_([SMSDeliveryStatus.SENT, SMSDeliveryStatus.SIMULATED]),
        )
        .order_by(SMSNotificationLog.created_at.desc())
        .first()
    )
    if recent is None or recent.created_at is None:
        return False
    return _ensure_utc(recent.created_at) >= cutoff


def dispatch_sms_for_alert(db: Session, panel: SolarPanel, alert: Alert) -> Optional[SMSNotificationLog]:
    """
    Evaluates SMS eligibility and cooldown for a newly raised alert, dispatches
    (or suppresses) SMS to every registered recipient mobile number, and records
    results in `sms_logs`.
    """
    severity = alert.level.value if hasattr(alert.level, "value") else str(alert.level)
    if severity not in ("WARNING", "CRITICAL"):
        return None

    cfg = get_or_create_sms_settings(db)
    now = _utc_now()
    detected_at = _ensure_utc(alert.created_at or now)
    alert_type = alert.alert_type.value if hasattr(alert.alert_type, "value") else str(alert.alert_type)
    message_body = format_sms_message(panel, alert_type, severity, alert.message, detected_at)
    recipients = resolve_recipients(db, cfg)
    provider, _ = active_provider_info()

    severity_enabled = (
        (severity == "CRITICAL" and cfg.notify_on_critical)
        or (severity == "WARNING" and cfg.notify_on_warning)
    )
    if not cfg.is_enabled or not severity_enabled:
        log = SMSNotificationLog(
            alert_id=alert.id,
            panel_id=panel.id,
            energy_dna_id=panel.energy_dna_id,
            panel_name=panel.name,
            alert_type=alert_type,
            severity=severity,
            recipient_number=recipients[0] if recipients else None,
            message_body=message_body,
            status=SMSDeliveryStatus.SKIPPED_DISABLED,
            provider=provider,
            cooldown_key=f"{panel.id}:{alert_type}:{severity}:disabled",
            created_at=now,
        )
        db.add(log)
        return log

    if not recipients:
        log = SMSNotificationLog(
            alert_id=alert.id,
            panel_id=panel.id,
            energy_dna_id=panel.energy_dna_id,
            panel_name=panel.name,
            alert_type=alert_type,
            severity=severity,
            recipient_number=None,
            message_body=message_body,
            status=SMSDeliveryStatus.SKIPPED_NO_RECIPIENT,
            provider=provider,
            error_detail="No registered mobile number found on user accounts or SMS settings.",
            cooldown_key=f"{panel.id}:{alert_type}:{severity}:none",
            created_at=now,
        )
        db.add(log)
        return log

    cooldown_minutes = cfg.critical_cooldown_minutes if severity == "CRITICAL" else cfg.warning_cooldown_minutes
    last_log = None
    for recipient in recipients:
        cooldown_key = f"{panel.id}:{alert_type}:{severity}:{recipient}"
        if _is_within_cooldown(db, cooldown_key, cooldown_minutes, now):
            last_log = SMSNotificationLog(
                alert_id=alert.id,
                panel_id=panel.id,
                energy_dna_id=panel.energy_dna_id,
                panel_name=panel.name,
                alert_type=alert_type,
                severity=severity,
                recipient_number=recipient,
                message_body=message_body,
                status=SMSDeliveryStatus.SUPPRESSED_COOLDOWN,
                provider=provider,
                error_detail=f"Suppressed duplicate {severity} alert within {cooldown_minutes}m cooldown.",
                cooldown_key=cooldown_key,
                created_at=now,
            )
            db.add(last_log)
            continue

        status_val, used_provider, provider_id, error_detail = _deliver_via_provider(recipient, message_body)
        last_log = SMSNotificationLog(
            alert_id=alert.id,
            panel_id=panel.id,
            energy_dna_id=panel.energy_dna_id,
            panel_name=panel.name,
            alert_type=alert_type,
            severity=severity,
            recipient_number=recipient,
            message_body=message_body,
            status=status_val,
            provider=used_provider,
            provider_message_id=provider_id,
            error_detail=error_detail,
            cooldown_key=cooldown_key,
            created_at=now,
        )
        db.add(last_log)
    return last_log


def send_test_sms(db: Session, override_number: Optional[str] = None, severity: str = "CRITICAL") -> SMSNotificationLog:
    cfg = get_or_create_sms_settings(db)
    if override_number:
        recipient = normalize_phone_number(override_number)
    else:
        recipients = resolve_recipients(db, cfg)
        recipient = recipients[0] if recipients else ""

    if not recipient:
        raise ValueError("Register a mobile number on your account or SMS settings first.")

    now = _utc_now()
    sample_panel = db.query(SolarPanel).order_by(SolarPanel.id.asc()).first()
    panel_id = sample_panel.id if sample_panel else None
    dna_id = sample_panel.energy_dna_id if sample_panel else "SDNA-TEST-00001"
    p_name = sample_panel.name if sample_panel else "Verification Panel"
    ts_str = now.strftime("%Y-%m-%d %H:%M:%S UTC")
    message_body = (
        f"[SolarDNA-X {severity} Alert] Panel: {dna_id} ({p_name}) | "
        f"Issue: Test Notification - SMS alert delivery verification | Time: {ts_str}"
    )

    status_val, used_provider, provider_id, error_detail = _deliver_via_provider(recipient, message_body)
    log = SMSNotificationLog(
        alert_id=None,
        panel_id=panel_id,
        energy_dna_id=dna_id,
        panel_name=p_name,
        alert_type="TEST_NOTIFICATION",
        severity=severity,
        recipient_number=recipient,
        message_body=message_body,
        status=status_val,
        provider=used_provider,
        provider_message_id=provider_id,
        error_detail=error_detail,
        cooldown_key=f"test:{recipient}",
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_sms_counts(db: Session) -> Dict[str, int]:
    rows = db.query(SMSNotificationLog.status, func.count(SMSNotificationLog.id)).group_by(SMSNotificationLog.status).all()
    counts = {s.value: 0 for s in SMSDeliveryStatus}
    for st, cnt in rows:
        key = st.value if hasattr(st, "value") else str(st)
        counts[key] = int(cnt)
    counts["dispatched"] = counts["SENT"] + counts["SIMULATED"]
    counts["total"] = sum(
        counts[k] for k in ("SENT", "SIMULATED", "SUPPRESSED_COOLDOWN", "FAILED", "SKIPPED_DISABLED", "SKIPPED_NO_RECIPIENT")
    )
    return counts
