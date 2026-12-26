
import os
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from database import (
    init_db,
    get_order,
    list_orders,
    create_demo_order,
    save_message,
    get_history,
    update_order,
    message_seen,
    mark_message_seen,
)

from ai_agent import generate_reply
from tms import update_tms_order
from whatsapp import send_whatsapp_text, verify_signature


# Load environment variables
load_dotenv()

# Project directory
BASE_DIR = Path(__file__).resolve().parent

# Create FastAPI application
app = FastAPI(
    title="Dellivery NDR Rescue",
    version="1.0.0"
)

# Serve static files using an absolute path
STATIC_DIR = BASE_DIR / "static"

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)

# WhatsApp configuration
VERIFY_TOKEN = os.getenv("WHATSAPP_VERIFY_TOKEN", "change-me")
WHATSAPP_APP_SECRET = os.getenv("WHATSAPP_APP_SECRET", "")


# Startup
@app.on_event("startup")
def startup():
    init_db()
    create_demo_order()


# Home page
@app.get("/", response_class=HTMLResponse)
def home():
    index_file = BASE_DIR / "static" / "index.html"

    if not index_file.exists():
        raise HTTPException(
            status_code=500,
            detail="Frontend file static/index.html not found"
        )

    return index_file.read_text(encoding="utf-8")


# Health check
@app.get("/health")
def health():
    return {
        "ok": True,
        "service": "dellivery-ndr-rescue"
    }


# Get all orders
@app.get("/api/orders")
def orders():
    return {
        "orders": list_orders()
    }


# Get a specific order
@app.get("/api/orders/{order_id}")
def order_detail(order_id: str):
    order = get_order(order_id=order_id)

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    return order


# Reset demo order
@app.post("/api/demo/seed")
def seed_demo():
    create_demo_order(reset=True)

    return {
        "ok": True,
        "message": "Demo order reset",
        "order": get_order(order_id="DL101")
    }


# Apply safe actions to the mock TMS
def apply_safe_action(order, result):
    """
    Only backend-validated actions update the mock TMS.
    """

    intent = result.get("intent", "other")
    slot = result.get("preferred_slot")
    address = result.get("corrected_address")

    # Retry delivery
    if intent == "retry_delivery":

        if not slot:
            return {
                "updated": False,
                "customer_note": ""
            }

        response = update_tms_order(
            order["order_id"],
            "REDELIVERY_REQUESTED",
            requested_slot=slot
        )

        update_order(
            order["order_id"],
            "REDELIVERY_REQUESTED",
            slot=slot
        )

        return {
            "updated": True,
            "tms": response,
            "customer_note": (
                "Your redelivery preference has been recorded. "
                "The delivery team will confirm the available slot."
            )
        }

    # Correct address
    if intent == "address_correction":

        if not address:
            return {
                "updated": False,
                "customer_note": ""
            }

        response = update_tms_order(
            order["order_id"],
            "ADDRESS_REVIEW_PENDING",
            pending_address=address
        )

        update_order(
            order["order_id"],
            "ADDRESS_REVIEW_PENDING",
            address=address
        )

        return {
            "updated": True,
            "tms": response,
            "customer_note": (
                "Your corrected address has been sent for verification. "
                "It will not be used until verified."
            )
        }

    # Order not placed / cancellation request
    if intent == "cancel_or_not_ordered":

        response = update_tms_order(
            order["order_id"],
            "HUMAN_REVIEW_REQUIRED"
        )

        update_order(
            order["order_id"],
            "HUMAN_REVIEW_REQUIRED"
        )

        return {
            "updated": True,
            "tms": response,
            "customer_note": (
                "I've flagged this for our support team. "
                "No cancellation has been made automatically."
            )
        }

    return {
        "updated": False,
        "customer_note": ""
    }


# Local browser chat
@app.post("/api/chat")
async def chat(payload: dict):

    order_id = payload.get("order_id", "DL101")
    message = (payload.get("message") or "").strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    order = get_order(order_id=order_id)

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    phone = order["phone"]

    save_message(phone, "user", message)

    history = get_history(phone)

    result = generate_reply(
        order,
        history,
        message
    )

    action = apply_safe_action(
        order,
        result
    )

    reply = result.get("reply") or (
        "Sorry, could you please clarify your delivery request?"
    )

    if action.get("customer_note"):
        reply += "\n\n" + action["customer_note"]

    save_message(
        phone,
        "assistant",
        reply
    )

    return {
        "reply": reply,
        "intent": result.get("intent", "other"),
        "action": action,
        "order": get_order(order_id=order_id),
        "ai_mode": result.get("ai_mode", "unknown")
    }


# WhatsApp webhook verification
@app.get("/webhook")
def verify_webhook(request: Request):

    params = request.query_params

    if (
        params.get("hub.mode") == "subscribe"
        and params.get("hub.verify_token") == VERIFY_TOKEN
    ):
        return PlainTextResponse(
            params.get("hub.challenge", "")
        )

    raise HTTPException(
        status_code=403,
        detail="Webhook verification failed"
    )


# WhatsApp incoming messages
@app.post("/webhook")
async def whatsapp_webhook(request: Request):

    raw = await request.body()

    # Verify Meta webhook signature
    if WHATSAPP_APP_SECRET:

        signature = request.headers.get(
            "X-Hub-Signature-256",
            ""
        )

        if not verify_signature(
            raw,
            signature,
            WHATSAPP_APP_SECRET
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid webhook signature"
            )

    data = await request.json()

    # Process incoming messages
    for entry in data.get("entry", []):

        for change in entry.get("changes", []):

            value = change.get("value", {})

            for msg in value.get("messages", []):

                msg_id = msg.get("id")

                if not msg_id or message_seen(msg_id):
                    continue

                mark_message_seen(msg_id)

                # Only process text messages
                if msg.get("type") != "text":
                    continue

                phone = msg.get("from", "")

                body = (
                    msg.get("text", {})
                    .get("body", "")
                    .strip()
                )

                if not phone or not body:
                    continue

                order = get_order(phone=phone)

                if not order:

                    send_whatsapp_text(
                        phone,
                        "We couldn't find an order linked to this number. "
                        "Please contact support."
                    )

                    continue

                save_message(
                    phone,
                    "user",
                    body
                )

                history = get_history(phone)

                result = generate_reply(
                    order,
                    history,
                    body
                )

                action = apply_safe_action(
                    order,
                    result
                )

                reply = result.get("reply") or (
                    "Could you please clarify your delivery request?"
                )

                if action.get("customer_note"):
                    reply += "\n\n" + action["customer_note"]

                save_message(
                    phone,
                    "assistant",
                    reply
                )

                send_whatsapp_text(
                    phone,
                    reply
                )

    return {
        "status": "received"
    }
