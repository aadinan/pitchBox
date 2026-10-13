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

Your server must expose a public HTTPS URL (e.g., via Cloudflare, Nginx, or an ngrok tunnel during development):

* **Endpoint URL:** `https://api.yourdomain.com/webhook/whatsapp`

### 2. Verify Webhook with Meta

1. In the App Dashboard, go to **WhatsApp** $\rightarrow$ **Configuration**.

2. Under **Webhook**, click **Edit**.

3. Enter:

   * **Callback URL:** `https://api.yourdomain.com/webhook/whatsapp`

   * **Verify Token:** A custom secret string defined by you (e.g., `pitchbox_secure_token_99`).

4. Click **Verify and Save**. (Meta sends an instant `GET` request with challenge parameters; your server must return the challenge integer to verify).

5. Under **Webhook Fields**, click **Manage** and subscribe to:

   * `messages` *(Required to receive user texts, button taps, and voice notes)*.

## 5. Environment Variables Configuration

Add these values into your backend environment file:

```
# Meta WhatsApp Cloud API Credentials
META_API_VERSION="v20.0"
WHATSAPP_PHONE_NUMBER_ID="YOUR_PERMANENT_PHONE_NUMBER_ID"
WHATSAPP_WABA_ID="YOUR_WHATSAPP_BUSINESS_ACCOUNT_ID"
WHATSAPP_ACCESS_TOKEN="EAAxxxxxx...PERMANENT_SYSTEM_USER_TOKEN"
WHATSAPP_VERIFY_TOKEN="pitchbox_secure_token_99"

# Webhook Base URL
BASE_WEBHOOK_URL="https://api.yourdomain.com"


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