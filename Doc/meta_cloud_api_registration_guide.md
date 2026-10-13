# PitchBox — Meta WhatsApp Cloud API Setup & Registration Guide

This operational manual walks you through setting up a dedicated phone number on the **Meta WhatsApp Cloud API** (direct connection with zero BSP monthly fees) for your turf booking platform.

## 1. Prerequisites Checklist

Before opening the Meta dashboard, ensure you have:

* **A dedicated physical SIM card / phone number:**

  * This number **must not** be currently registered on the consumer WhatsApp or WhatsApp Business mobile apps.

  * If it is already registered, you must go to `WhatsApp Settings -> Account -> Delete My Account` to release the number.

* **A Facebook Account:** In good standing to access Meta for Developers and Meta Business Suite.

* **Business Proof (for verification in India):**

  * Udyam Registration Certificate (instant & free via MSME portal) **OR** GSTIN certificate **OR** Business PAN.

  * Electricity/utility bill or bank statement showing the business legal name and address.

* **Credit/Debit Card:** International transactions enabled (for Meta utility message billing beyond the free tier).

## 2. Step-by-Step Meta Cloud API Onboarding

### Step 1: Create a Meta for Developers Account

1. Navigate to [developers.facebook.com](https://developers.facebook.com?utm_source=gemini).

2. Log in with your standard Facebook credentials.

3. Click **Get Started** (or **My Apps**) and accept the Meta Developer Terms.

### Step 2: Create a Meta App

1. Go to **My Apps** $\rightarrow$ **Create App**.

2. Select **Other** as the use case $\rightarrow$ Click **Next**.

3. Select **Business** as the App Type $\rightarrow$ Click **Next**.

4. Fill in the App Details:

   * **App Name:** `PitchBox` (or your turf brand name).

   * **App Contact Email:** Your developer/admin email.

   * **Business Account:** Select your existing Meta Business Portfolio if available; otherwise, choose "No Business Account yet" (Meta will create one).

5. Click **Create App**.

### Step 3: Add WhatsApp Product to the App

1. Inside your App Dashboard, scroll down to the **Add products to your app** section.

2. Locate **WhatsApp** and click **Set Up**.

3. Under the left sidebar, navigate to **WhatsApp** $\rightarrow$ **API Setup**.

4. You will see a temporary test phone number provided by Meta, along with:

   * **Temporary Access Token** (valid for 24 hours).

   * **Phone Number ID** (for testing).

   * **WhatsApp Business Account (WABA) ID**.

### Step 4: Register the Live Dedicated Turf Phone Number

To move from the sandbox test number to your dedicated turf SIM:

1. On the **API Setup** page, scroll down to **Step 5: Add a phone number**.

2. Click **Add phone number**.

3. Configure the Profile:

   * **WhatsApp Business Profile Display Name:** Enter the public name of the venue (e.g., `GreenField Sports Arena`).

   * **Category:** Select `Sports & Recreation`.

   * **Business Description:** Brief tagline (e.g., `Box Cricket & 5s/7s Football Pitch Booking`).

4. Enter the phone number (+91 XXXXX XXXXX).

5. Choose verification method: **SMS** or **Phone Call**.

6. Enter the 6-digit OTP received on the dedicated SIM to complete registration.

7. Note down the permanent **Phone Number ID** generated for this live number.

## 3. Generate a Permanent System User Token

*The default access token on the API Setup page expires after 24 hours. Production systems require a non-expiring System User Token.*

1. Open **Meta Business Settings** at [business.facebook.com/settings](https://business.facebook.com/settings?utm_source=gemini).

2. In the left navigation, go to **Users** $\rightarrow$ **System Users**.

3. Click **Add**, name the user (e.g., `pitchbox-engine`), and set the role to **Admin**.

4. Click **Add Assets**:

   * Under **Apps**, select `PitchBox` $\rightarrow$ Toggle on **Full Control (Manage App)**.

5. Click **Generate New Token**:

   * Select your app: `PitchBox`.

   * Token Expiration: **Never**.

   * Required Scopes / Permissions:

     * `whatsapp_business_messaging`

     * `whatsapp_business_management`

6. Click **Generate Token** and immediately copy the string. Store it securely in your `.env` file as `WHATSAPP_ACCESS_TOKEN`.

## 4. Configure Inbound Webhooks

Your backend server needs to listen for inbound messages and delivery receipts.

```
+-------------------+        Inbound HTTP POST (JSON)        +-------------------+
|  Meta Cloud API   | =====================================> | FastAPI / Node.js |
|  Webhook Engine   | <===================================== |  Backend Server   |
+-------------------+     Returns HTTP 200 OK (< 3s)         +-------------------+


```

### 1. Set Up the Endpoint

Your server must expose a public HTTPS URL (e.g., via Cloudflare Quick Tunnel during development, or Nginx / Caddy in production):

* **Canonical Webhook URL:** `https://<your-domain-or-subdomain>/api/v1/whatsapp`
* **Alternative / Legacy Alias URL:** `https://<your-domain-or-subdomain>/webhook/whatsapp`

#### Local Development via Free Cloudflare Quick Tunnel (trycloudflare.com)
Launch an instant outbound TLS tunnel directly to your local FastAPI backend:
```powershell
& "C:\Program Files (x86)\cloudflared\cloudflared.exe" tunnel --edge-ip-version 4 --protocol http2 --url http://localhost:8000
```
This generates a live public HTTPS address (e.g., `https://los-walls-conviction-definitely.trycloudflare.com`).

### 2. Verify Webhook with Meta

1. In the App Dashboard, go to **WhatsApp** $\rightarrow$ **Configuration**.

2. Under **Webhook**, click **Edit**.

3. Enter:

   * **Callback URL:** `https://<your-tunnel-subdomain>.trycloudflare.com/api/v1/whatsapp`
   * **Verify Token:** `pitchbox_verify_token_secure` (or the custom string configured in your `.env`).

4. Click **Verify and Save**. Meta sends an instant `GET` request with challenge parameters (`hub.mode`, `hub.verify_token`, `hub.challenge`); your FastAPI server validates the token and returns the challenge string (HTTP 200).

5. Under **Webhook Fields**, click **Manage** and subscribe to:

   * `messages` *(Required to receive user texts, button taps, and voice notes)*.

## 5. Environment Variables Configuration

Store all credentials securely in your root `.env` file (which is tracked in `.gitignore` to prevent credential leakage). PitchBox supports standard and alias names out of the box:

```bash
# ==============================================================================
# Meta WhatsApp Cloud API Credentials
# ==============================================================================
# Permanent System User Token generated from Meta Business Settings
META_WHATSAPP_TOKEN="EAAMVMkXCLFgBSlXAV..."
WHATSAPP_ACCESS_TOKEN="EAAMVMkXCLFgBSlXAV..."

# Dedicated WhatsApp Business Phone Number ID (from Step 4)
META_PHONE_ID="1367695476429114"
META_PHONE_NUMBER_ID="1367695476429114"
WHATSAPP_PHONE_NUMBER_ID="1367695476429114"

# Meta App Secret (from App Dashboard -> App Settings -> Basic) for HMAC-SHA256 signature verification
META_APP_SECRET="sample_meta_secret_for_hmac_256"

# Webhook Verification Handshake Token (matches Meta Dashboard Webhook Configuration)
META_VERIFY_TOKEN="pitchbox_verify_token_secure"
META_WEBHOOK_VERIFY_TOKEN="pitchbox_verify_token_secure"
WHATSAPP_VERIFY_TOKEN="pitchbox_verify_token_secure"

# Server Host & Port
HOST="0.0.0.0"
PORT=8000
```

## 6. Business Verification (Indian Entities)

While unverified accounts can send messages to a limited number of recipients per day, full verification unlocks higher messaging tiers:

1. Go to **Business Settings** $\rightarrow$ **Security Center** $\rightarrow$ **Business Verification**.

2. Click **Start Verification**.

3. Submit legal details matching your document:

   * **Legal Business Name:** Matches Udyam Certificate or GSTIN exactly.

   * **Official Address:** Matches utility bill or registration certificate.

   * **Phone Number:** An admin phone number that can receive an OTP.

4. Approval typically takes between **24 to 72 hours**.