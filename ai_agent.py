import os, json
from dotenv import load_dotenv

load_dotenv()

SYSTEM_PROMPT = """
You are Dellivery's polite delivery-rescue assistant. Help resolve a failed delivery.
Understand English, Hindi and Hinglish; reply in the language the customer uses.
Be concise, respectful and never pressure the customer.

Return ONLY a JSON object with:
{
 "reply": "natural message to customer",
 "intent": "retry_delivery | address_correction | cancel_or_not_ordered | question | other",
 "preferred_slot": "specific customer-requested day/time or null",
 "corrected_address": "full corrected address supplied by customer or null"
}

Rules:
- Do not invent available delivery slots, dates, prices, order details or completion.
- If customer agrees to redelivery but gives no day/time, ask which day/time works.
- Only set preferred_slot when customer clearly specifies a preference.
- For address correction, ask for the full corrected address if missing.
- For "not ordered", refusal, cancellation, or suspected fraud, use cancel_or_not_ordered and explain that a human team will review; never cancel automatically.
- Do not infer a corrected address from vague text.
- If the message is a question, answer only using supplied order context; otherwise say support can help.
"""

def fallback_intent(message):
    """Deterministic local fallback so the project runs without an API key."""
    m = message.lower()
    if any(x in m for x in ["not ordered", "didn't order", "did not order", "cancel", "नहीं मंगाया", "order nahi"]):
        return {"reply": "I understand. I'll flag this for our support team to review. No cancellation has been made yet.",
                "intent": "cancel_or_not_ordered", "preferred_slot": None, "corrected_address": None, "ai_mode": "demo"}
    if any(x in m for x in ["address", "गलत पता", "पता गलत", "change my location"]):
        return {"reply": "Please share your complete corrected delivery address, including area and PIN code.",
                "intent": "address_correction", "preferred_slot": None, "corrected_address": None, "ai_mode": "demo"}
    if any(x in m for x in ["tomorrow", "today", "morning", "evening", "कल", "आज", "सुबह", "शाम"]):
        return {"reply": "Thanks. I'll record your preferred redelivery time for the delivery team.",
                "intent": "retry_delivery", "preferred_slot": message, "corrected_address": None, "ai_mode": "demo"}
    if any(x in m for x in ["deliver", "delivery", "try again", "redeliver", "भेज", "डिलीवरी"]):
        return {"reply": "Sure. Which day and time would be convenient for another delivery attempt?",
                "intent": "retry_delivery", "preferred_slot": None, "corrected_address": None, "ai_mode": "demo"}
    return {"reply": "I'm here to help with your delivery. Would you like another delivery attempt, or do you need to update your address?",
            "intent": "other", "preferred_slot": None, "corrected_address": None, "ai_mode": "demo"}

def generate_reply(order, history, message):
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "paste_your_key_here":
        return fallback_intent(message)
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        context = {
            "order": {k: order.get(k) for k in ["order_id", "customer_name", "address", "ndr_reason", "status"]},
            "recent_conversation": history[-10:],
            "latest_customer_message": message
        }
        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            instructions=SYSTEM_PROMPT,
            input=json.dumps(context, ensure_ascii=False),
            text={"format": {"type": "json_object"}},
            store=False
        )
        result = json.loads(response.output_text)
        result["ai_mode"] = "openai"
        return result
    except Exception as exc:
        # Keep the demo available if the AI service is temporarily unavailable.
        print("OpenAI error; using local fallback:", repr(exc))
        result = fallback_intent(message)
        result["ai_mode"] = "fallback_after_api_error"
        return result
