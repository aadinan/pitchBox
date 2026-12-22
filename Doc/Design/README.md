# BoxMyPitch Design System Documentation

This folder (`Doc/design/`) is the structured design reference for **BoxMyPitch** across all product surfaces:

1. **Web CRM & Owner HQ** (`frontend/` → `app.boxmypitch.in`)
2. **Marketing Site & Consumer Web Portal** (`marketing/` → `boxmypitch.in` & `boxmypitch.in/turfs`)
3. **Flutter Caretaker App** (`caretaker_app/` → Android APK)
4. **WhatsApp Bot & PIL Graphics** (`backend/app/services/pil_grid.py` & `whatsapp_deck.py`)

---

## Relationship with Root `DESIGN.md`

* **`/DESIGN.md` (Repo Root):** The concise, machine-readable contract that AI coding agents (Antigravity / Gemini) read automatically on every task.
* **`Doc/design/` (This Folder):** The detailed human-and-agent reference library—brand rules, JSON tokens, 10-state copy examples, surface specs, and QA checklists.

> **Rule of Thumb:** Whenever you change a brand color, font scale, or policy copy, update `Doc/design/tokens.json` and `Doc/design/brand-book.md` first, then sync the summary into `/DESIGN.md`.

---

## Folder Map

```text
Doc/design/
├── README.md                    # This index
├── brand-book.md                # Pomelli Brand Book: logo, typography, colors, voice
├── tokens.json                  # Canonical design tokens (Tailwind, Flutter, PIL)
├── states-playbook.md           # Mandatory 10-State UI copy & behaviour rules
├── surfaces.md                  # Per-surface layout, component, and technical rules
├── a11y-and-qa-checklist.md     # Contrast, IST timezone, and pre-deploy QA gates
└── assets/
    ├── boxmypitch-brand-book-pomelli.pdf
    ├── boxmypitch-icon.png      # 1024x1024 dark blueprint "b" app icon
    ├── boxmypitch-wordmark.png  # Transparent horizontal wordmark (no watermark)
    └── references/
        ├── schedule-card-ref.png
        └── match-pass-ref.png
```

## What NOT to Store Here
* Do not duplicate React/Flutter source code here.
* Do not commit `.env` secrets, API keys, or real customer/venue PII dumps.