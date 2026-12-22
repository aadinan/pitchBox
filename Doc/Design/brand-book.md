# BoxMyPitch — Brand Book

## 1. Brand Overview

**BoxMyPitch** is an automated booking and venue management platform built for sports turfs and box cricket arenas across India. We empower venue owners with 24/7 WhatsApp slot booking, real-time POS sync, a direct Consumer Web Portal, and instant Cashfree UPI advance collection to eliminate double-bookings and boost venue revenue.

> **Core Tagline:** *"Turn your turf's WhatsApp into an automated booking desk."*

---

## 2. Brand Logo & Usage Rules

BoxMyPitch uses two primary marks stored in `Doc/design/assets/`:

1. **App Icon (`boxmypitch-icon.png`):**
   * Dark slate/obsidian multi-sport blueprint background with a bold Frost Blue (`#DCFCE7`) lowercase **`b`** and emerald pitch-center dot.
   * **Use for:** Android Caretaker App launcher icon (`mipmap-*`), website favicons, PWA manifest icons, and WhatsApp Business profile picture.
   * **Adaptive Icon Tip:** Keep the dark blueprint background full-bleed so Android circular/squircle masks do not clip the `b`.

2. **Horizontal Wordmark (`boxmypitch-wordmark.png`):**
   * **`box`** in Obsidian Black (`#111827`) with a stylized football `o`, **`mypitch`** in Forest Green (`#15803D`), underlined by a clean green arc.
   * **Full lockup (with *"MULTI-SPORTS BOOKING PLATFORM"* subtitle):** Use on hero banners, legal agreements (Kerala e-Stamp DOCX), pitch decks, and large headers.
   * **Compact lockup (wordmark only, no subtitle):** Use in CRM sidebar headers, mobile top bars, and PIL Match Pass headers so it remains sharp at small heights.

### Clear Space & Minimum Size
* **Clear Space:** Maintain generous clear space around the logo (`140 px` on full-scale marketing layouts, or minimum `0.5×` logo height in compact UI headers). Never crowd the logo with text, borders, or badges.
* **Minimum Width:** Do not render the horizontal wordmark smaller than **`152 px`** (`1.58 inch`) wide. Below this size, switch to the square `b` app icon.

---

## 3. Typography

* **Primary Typeface:** **`Inter`** (Google Fonts / bundled `.ttf` for Flutter & Pillow PIL).
* **Weights Used:**
  * `400 Regular` — Body copy, table cells, helper text
  * `500 Medium` — Labels, navigation items, status pills
  * `600 SemiBold` — Card titles, buttons, section headers
  * `700 Bold` — Page titles, KPI figures, Match Pass headings
* **Numeric Alignment:** Always apply `tabular-nums` (`font-variant-numeric: tabular-nums`) on currency (`₹`), countdown timers (`04:59`), slot times (`10:00 PM`), and report columns.

---

## 4. Official Color Palette

| Color Name | Hex | RGB | CMYK | HSL | Primary Role |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Brunswick Green** | `#004D40` | `0, 77, 64` | `100%, 0%, 17%, 70%` | `170, 100%, 15%` | Primary dark brand green, header banners, hover states |
| **Forest Green** | `#15803D` | `21, 128, 61` | `84%, 0%, 52%, 50%` | `142, 72%, 29%` | Primary CTA buttons, active tabs, `mypitch` wordmark |
| **Frost Blue** | `#DCFCE7` | `220, 252, 231` | `13%, 0%, 8%, 1%` | `141, 84%, 93%` | Soft mint highlights, `OPEN` badges, active chip fills |
| **Chalk White** | `#F8F7F4` | `248, 247, 244` | `0%, 0%, 2%, 3%` | `45, 22%, 96%` | Page canvas background (light SaaS surfaces) |
| **Obsidian Black** | `#111827` | `17, 24, 39` | `56%, 38%, 0%, 85%` | `221, 39%, 11%` | Primary headings, body text, dark stadium PIL cards |

---

## 5. Aesthetic & Brand Voice

* **Core Values:** Automation, Transparency, Reliability, Efficiency.
* **Visual Aesthetic:**
  * Modernist Functionalism
  * Structured Geometry
  * Athletic-Tech Polish
  * Streamlined Symmetry
  * Monolithic Restraint
* **Tone of Voice:** Professional, Direct, Clear, Solution-oriented.
  * Write in crisp Indian English (`₹`, `IST`, `UPI`, `Soundbox`, `Turf`, `Pitch`).
  * Avoid filler, slang, or vague apologies ("Oops!", "Something went wrong"). Always state what happened, whether data/money is safe, and what to do next.