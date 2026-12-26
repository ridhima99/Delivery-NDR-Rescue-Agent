import os, requests, hmac, hashlib
from dotenv import load_dotenv
load_dotenv()

def send_whatsapp_text(to, body):
    token = os.getenv("WHATSAPP_TOKEN", "")
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    version = os.getenv("META_GRAPH_VERSION", "v23.0")
    if not token or not phone_id or token.startswith("paste_"):
        print(f"[WHATSAPP DEMO] to={to}: {body}")
        return {"demo": True, "message": "WhatsApp credentials not configured"}
    url = f"https://graph.facebook.com/{version}/{phone_id}/messages"
    response = requests.post(url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"messaging_product": "whatsapp", "recipient_type": "individual",
              "to": to, "type": "text", "text": {"preview_url": False, "body": body}},
        timeout=20)
    response.raise_for_status()
    return response.json()

def verify_signature(raw_body, signature_header, app_secret):
    if not signature_header or not app_secret:
        return False
    expected = "sha256=" + hmac.new(app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)
