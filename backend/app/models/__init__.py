"""
Import every model so Base.metadata is fully populated for
Base.metadata.create_all() (tests / seed script) and Alembic autogenerate.
"""
from app.models.user import Role, User, RoleName
from app.models.panel import SolarPanel, PanelStatus
from app.models.energy_dna import EnergyDNA
from app.models.telemetry import SensorReading, ProcessedReading, DataSource
from app.models.prediction import HealthPrediction, FaultPrediction, RULPrediction, ModelVersion
from app.models.maintenance import MaintenanceRecord, MaintenancePriority, MaintenanceStatus
from app.models.alert import Alert, Notification, AlertLevel, AlertType
from app.models.sms import SMSSettings, SMSNotificationLog, SMSDeliveryStatus
from app.models.dataset import Dataset
from app.models.audit import AuditLog

__all__ = [
    "Role", "User", "RoleName",
    "SolarPanel", "PanelStatus",
    "EnergyDNA",
    "SensorReading", "ProcessedReading", "DataSource",
    "HealthPrediction", "FaultPrediction", "RULPrediction", "ModelVersion",
    "MaintenanceRecord", "MaintenancePriority", "MaintenanceStatus",
    "Alert", "Notification", "AlertLevel", "AlertType",
    "SMSSettings", "SMSNotificationLog", "SMSDeliveryStatus",
    "Dataset",
    "AuditLog",
]
