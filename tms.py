"""Mock Transport Management System adapter.

Replace this adapter with Dellivery's real TMS API once credentials/docs are supplied.
"""
from datetime import datetime, timezone

def update_tms_order(order_id, status, requested_slot=None, pending_address=None):
    # This mock represents a successful update to the transport system.
    return {
        "ok": True,
        "system": "MOCK_TMS",
        "order_id": order_id,
        "status": status,
        "requested_slot": requested_slot,
        "pending_address": pending_address,
        "updated_at": datetime.now(timezone.utc).isoformat()
    }
