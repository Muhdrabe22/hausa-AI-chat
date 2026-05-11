# 📱 WhatsApp Bot — Meta Cloud API Setup Guide

This guide walks you through connecting Aminu AI to WhatsApp using the
Meta Cloud API (free tier — 1,000 conversations/month free).

---

## Flow Overview

```
User WhatsApp message
        │
        ▼
Meta Cloud API
        │  POST (webhook)
        ▼
Your Server (FastAPI)
  /api/whatsapp/webhook
        │
        ├── text  → LLM → reply text
        ├── voice → Whisper STT → LLM → reply text + audio
        └── image → Qwen2-VL → LLM → reply text
        │
        ▼
Meta Cloud API → WhatsApp user
```

---

## Step 1 — Create Meta Developer App

1. Go to https://developers.facebook.com
2. Click **My Apps** → **Create App**
3. Select **Business** type
4. Give it a name: `Aminu AI`
5. Under **Add Products**, find **WhatsApp** → click **Set Up**

---

## Step 2 — Get API Credentials

In your app dashboard → **WhatsApp** → **API Setup**:

| Field | Where to find it | .env variable |
|---|---|---|
| Phone Number ID | API Setup page | `WHATSAPP_PHONE_NUMBER_ID` |
| Temporary access token | API Setup page (24h) | `WHATSAPP_TOKEN` (use permanent below) |
| App Secret | App Settings → Basic | `WHATSAPP_APP_SECRET` |

### Get a Permanent Access Token
The temporary token expires in 24h. For production:

1. Go to **Business Settings** → **System Users** → **Add**
2. Name it `aminu-bot`, role: **Admin**
3. Click **Generate New Token** → select your app → grant `whatsapp_business_messaging` permission
4. Copy the token → paste as `WHATSAPP_TOKEN` in `.env`

---

## Step 3 — Add a Test Phone Number (Dev/Test)

In **WhatsApp** → **API Setup**:
- Meta gives you a free test number
- Add your personal WhatsApp number as a recipient (verification code sent)
- You can now send test messages to your bot

---

## Step 4 — Deploy Your Backend (Public HTTPS Required)

Meta webhook requires a **public HTTPS URL**.
Options:

### Option A — ngrok (for local testing)
```bash
# Install ngrok
npm install -g ngrok

# Expose local FastAPI
ngrok http 8000

# You'll get a URL like: https://abc123.ngrok.io
# Your webhook URL = https://abc123.ngrok.io/api/whatsapp/webhook
```

### Option B — DigitalOcean / Hetzner (production)
```bash
# On your server
docker-compose up -d

# Add NGINX + SSL (Let's Encrypt)
sudo apt install nginx certbot python3-certbot-nginx

# NGINX config (/etc/nginx/sites-available/aminu-ai)
server {
    server_name yourdomain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}

sudo certbot --nginx -d yourdomain.com
# Webhook URL = https://yourdomain.com/api/whatsapp/webhook
```

---

## Step 5 — Register the Webhook

In Meta Developer Portal → **WhatsApp** → **Configuration**:

1. **Callback URL**: `https://yourdomain.com/api/whatsapp/webhook`
2. **Verify token**: whatever you set as `WHATSAPP_VERIFY_TOKEN` in `.env`
   (default: `aminu_ai_verify_2024`)
3. Click **Verify and Save**

FastAPI will auto-respond to Meta's verification challenge.

4. Under **Webhook fields**, subscribe to: `messages` ✅

---

## Step 6 — Configure .env

```env
WHATSAPP_TOKEN=your_permanent_system_user_token
WHATSAPP_PHONE_NUMBER_ID=123456789012345
WHATSAPP_VERIFY_TOKEN=aminu_ai_verify_2024
WHATSAPP_APP_SECRET=your_app_secret_from_basic_settings
WHATSAPP_API_VERSION=v19.0
```

Restart your backend:
```bash
docker-compose restart backend
```

---

## Step 7 — Test the Bot

Send a WhatsApp message to your test number:

```
Sannu Aminu!
```

Expected flow:
1. Meta receives message → POSTs to your webhook
2. FastAPI marks as read (blue ticks appear)
3. LLM generates reply
4. Bot sends reply back via Meta API

---

## Step 8 — Go Live (Production)

To message users outside your test list, submit for **Production access**:

1. In Meta Portal → App Dashboard → **App Review**
2. Request permission: `whatsapp_business_messaging`
3. Submit use case: "Hausa language AI assistant for general help and cultural Q&A"
4. Meta reviews (usually 1–5 business days)

After approval: **1,000 free conversations/month**, then ~$0.005–$0.08 per conversation.

---

## API Endpoints Added

| Endpoint | Method | Description |
|---|---|---|
| `/api/whatsapp/webhook` | GET | Meta webhook verification |
| `/api/whatsapp/webhook` | POST | Incoming messages |
| `/api/whatsapp/status` | GET | Integration health check |

---

## Message Types Supported

| WhatsApp type | Handler | Response |
|---|---|---|
| Text | LLM direct | Text reply |
| Voice note | Whisper STT → LLM → TTS | Text + audio reply |
| Image (+ caption) | Qwen2-VL → LLM | Text description + reply |
| Sticker | Static response | Friendly text |
| Other | Static response | "Not supported" message |

---

## Troubleshooting

**Webhook verification fails**
→ Make sure your server is running and publicly reachable
→ Check `WHATSAPP_VERIFY_TOKEN` matches what you entered in Meta Portal

**Messages not received**
→ Check webhook subscription includes `messages`
→ Check server logs: `docker-compose logs backend -f`

**Bot not replying**
→ Check `WHATSAPP_TOKEN` is valid and not expired
→ Check `WHATSAPP_PHONE_NUMBER_ID` is correct
→ Visit `/api/whatsapp/status` for config check

**Voice not transcribed**
→ Whisper model needs ffmpeg — already in Dockerfile
→ Check `WHISPER_MODEL=base` is set

**TTS audio not sent**
→ Requires public HTTPS URL for audio file
→ Only works in production (not ngrok — audio files need stable URL)
