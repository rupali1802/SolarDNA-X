"""
Alerts: list + acknowledge (§39). Also triggers the sensor-offline scan
(§40) so stale panels surface without needing a separate scheduler process.
"""
from typing import Optional, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.alert import Alert
from app.models.sms import SMSNotificationLog, SMSSettings, SMSDeliveryStatus
from app.models.audit import AuditLog
from app.schemas.alert import AlertOut
from app.schemas.sms import (
    SMSSettingsIn,
    SMSSettingsOut,
    SMSNotificationOut,
    SMSLogsResponse,
    SMSTestRequest,
)
from app.api.deps import require_operator_or_admin
from app.services.alert_service import check_sensor_offline, format_alert_message
from app.services.sms_service import (
    active_provider_info,
    get_or_create_sms_settings,
    get_registered_account_recipients,
    get_sms_counts,
    resolve_recipients,
    send_test_sms,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])


def _to_out(a: Alert) -> AlertOut:
    panel = a.panel
    return AlertOut(
        id=a.id, panel_id=a.panel_id, panel_name=panel.name if panel else None,
        energy_dna_id=panel.energy_dna_id if panel else None,
        alert_type=a.alert_type.value, level=a.level.value, message=format_alert_message(a),
        is_acknowledged=a.is_acknowledged, acknowledged_at=a.acknowledged_at, created_at=a.created_at,
    )


def _sms_settings_to_out(db: Session, cfg: SMSSettings) -> SMSSettingsOut:
    provider, configured = active_provider_info()
    return SMSSettingsOut(
        mobile_number=cfg.mobile_number or "",
        registered_accounts=get_registered_account_recipients(db),
        effective_recipients=resolve_recipients(db, cfg),
        is_enabled=cfg.is_enabled,
        notify_on_warning=cfg.notify_on_warning,
        notify_on_critical=cfg.notify_on_critical,
        warning_cooldown_minutes=cfg.warning_cooldown_minutes,
        critical_cooldown_minutes=cfg.critical_cooldown_minutes,
        active_provider=provider,
        gateway_configured=configured,
        updated_at=cfg.updated_at,
    )


def _sms_log_to_out(log: SMSNotificationLog) -> SMSNotificationOut:
    return SMSNotificationOut(
        id=log.id,
        alert_id=log.alert_id,
        panel_id=log.panel_id,
        energy_dna_id=log.energy_dna_id,
        panel_name=log.panel_name,
        alert_type=log.alert_type,
        severity=log.severity,
        recipient_number=log.recipient_number,
        message_body=log.message_body,
        status=log.status.value if hasattr(log.status, "value") else str(log.status),
        provider=log.provider,
        provider_message_id=log.provider_message_id,
        error_detail=log.error_detail,
        created_at=log.created_at,
    )


@router.get("", response_model=List[AlertOut])
def list_alerts(panel_id: Optional[int] = None, acknowledged: Optional[bool] = None,
                 db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    check_sensor_offline(db)
    query = db.query(Alert)
    if panel_id:
        query = query.filter(Alert.panel_id == panel_id)
    if acknowledged is not None:
        query = query.filter(Alert.is_acknowledged == acknowledged)
    alerts = query.order_by(Alert.created_at.desc()).limit(500).all()
    return [_to_out(a) for a in alerts]


@router.patch("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db), user: User = Depends(require_operator_or_admin)):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.is_acknowledged = True
    alert.acknowledged_by = user.id
    alert.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(alert)
    return _to_out(alert)


@router.get("/sms/settings", response_model=SMSSettingsOut)
def get_sms_settings(db: Session = Depends(get_db), _user: User = Depends(require_operator_or_admin)):
    cfg = get_or_create_sms_settings(db)
    db.commit()
    return _sms_settings_to_out(db, cfg)


@router.put("/sms/settings", response_model=SMSSettingsOut)
def update_sms_settings(
    payload: SMSSettingsIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_operator_or_admin),
):
    cfg = get_or_create_sms_settings(db)
    cfg.mobile_number = payload.mobile_number
    cfg.is_enabled = payload.is_enabled
    cfg.notify_on_warning = payload.notify_on_warning
    cfg.notify_on_critical = payload.notify_on_critical
    cfg.warning_cooldown_minutes = payload.warning_cooldown_minutes
    cfg.critical_cooldown_minutes = payload.critical_cooldown_minutes
    cfg.updated_by = user.id
    db.add(AuditLog(
        user_id=user.id,
        action="UPDATE_SMS_SETTINGS",
        object_type="sms_settings",
        object_id=str(cfg.id),
        details={
            "mobile_number": cfg.mobile_number,
            "is_enabled": cfg.is_enabled,
            "warning_cooldown_minutes": cfg.warning_cooldown_minutes,
            "critical_cooldown_minutes": cfg.critical_cooldown_minutes,
        },
    ))
    db.commit()
    db.refresh(cfg)
    return _sms_settings_to_out(db, cfg)


@router.get("/sms/logs", response_model=SMSLogsResponse)
def list_sms_logs(
    panel_id: Optional[int] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(require_operator_or_admin),
):
    cfg = get_or_create_sms_settings(db)
    query = db.query(SMSNotificationLog)
    if panel_id:
        query = query.filter(SMSNotificationLog.panel_id == panel_id)
    if severity:
        query = query.filter(SMSNotificationLog.severity == severity.upper())
    if status:
        try:
            query = query.filter(SMSNotificationLog.status == SMSDeliveryStatus(status.upper()))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid SMS status '{status}'")

    logs = query.order_by(SMSNotificationLog.created_at.desc(), SMSNotificationLog.id.desc()).limit(limit).all()
    counts = get_sms_counts(db)
    db.commit()
    return SMSLogsResponse(
        settings=_sms_settings_to_out(db, cfg),
        counts=counts,
        logs=[_sms_log_to_out(item) for item in logs],
    )


@router.post("/sms/test", response_model=SMSNotificationOut)
def trigger_test_sms(
    payload: SMSTestRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(require_operator_or_admin),
):
    try:
        log = send_test_sms(db, override_number=payload.mobile_number, severity=payload.severity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return _sms_log_to_out(log)
