# Dellivery NDR Rescue

A runnable starter project for an AI-assisted Non-Delivery Report (NDR) rescue workflow.

## What is included

- FastAPI backend
- Browser-based WhatsApp-style chat demo
- SQLite order and conversation storage
- OpenAI Responses API integration (optional; local fallback works without a key)
- Mock Transport Management System (TMS) adapter
- Optional Meta WhatsApp Cloud API webhook and outbound messaging
- Duplicate webhook message protection
- Basic webhook signature verification when `WHATSAPP_APP_SECRET` is configured

> This is a demonstration scaffold, not a production deployment. It uses a mock TMS and a sample customer. It does not actually book a delivery slot.

## Requirements

- Python 3.10+
- VS Code or another editor
- Optional: OpenAI API key
- Optional: Meta WhatsApp Business Cloud API credentials

## Windows setup

Open PowerShell in this folder:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation, run this in the current terminal:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

Edit `.env`. For a no-credentials local demo, leave the placeholder values as they are.

Start the server:
```powershell
uvicorn app:app --reload
```

Open:
- http://127.0.0.1:8000 — chat demo
- http://127.0.0.1:8000/docs — API documentation
- http://127.0.0.1:8000/health — health check

## macOS / Linux setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --reload
```

## Try the demo

The sample order is `DL101`, customer Rahul, phone `919876543210`.

Try these messages in the browser chat:
- `Please deliver tomorrow evening`
- `My address is wrong`
- `I never ordered this`
- `कल सुबह भेज देना`

The local fallback understands a few common phrases. Add a valid OpenAI API key to `.env` and restart the server for model-powered multilingual intent extraction.

The demo chat updates the mock order record for redelivery requests, address review, and human review. It does not contact a real courier.

## OpenAI configuration

Set:
```env
OPENAI_API_KEY=your_real_api_key
OPENAI_MODEL=gpt-4.1-mini
```

The application uses the OpenAI Python SDK Responses API. The AI returns structured JSON, but the backend validates the intent before changing the mock TMS record.

## WhatsApp Cloud API setup (optional)

1. Create/configure a Meta developer app and WhatsApp Business Platform account.
2. Obtain a WhatsApp access token and phone number ID.
3. Set `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, and `META_GRAPH_VERSION` in `.env`.
4. For signature validation, set the Meta app secret in `WHATSAPP_APP_SECRET`.
5. Expose the local app over HTTPS using a tunnel such as ngrok.
6. Configure the Meta webhook callback URL as `https://YOUR-PUBLIC-HOST/webhook`.
7. Set the same verify token in Meta and `.env`, then subscribe to the `messages` webhook field.
8. Use Meta-approved message templates for business-initiated messages outside the 24-hour customer service window. Customers must have opted in.

The app's GET `/webhook` endpoint handles Meta verification. POST `/webhook` receives text messages and responds using the configured WhatsApp number.

For a real deployment, also configure HTTPS, secret management, access controls, monitoring, rate limiting, robust retry queues, data retention rules, and a proper webhook event worker.

## Replace the mock TMS

Edit `tms.py`. Replace `update_tms_order()` with Dellivery's actual documented API call after you receive:
- API base URL
- Authentication method
- NDR event payload/schema
- Redelivery endpoint and allowed status transitions
- Address correction and cancellation rules

Do not assume endpoint paths or status names. Confirm them with Dellivery. Only tell a customer an action is completed after the TMS confirms success.

## GitHub

Create a new empty repository on GitHub, then run:

```bash
git init
git add .
git commit -m "Initial Dellivery NDR rescue agent"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/dellivery-ndr-rescue.git
git push -u origin main
```

Never commit `.env`, access tokens, API keys, customer phone numbers, or real customer data.

Live Link : https://delivery-ndr-rescue-agent.vercel.app/
