#!/usr/bin/env python3
"""
crawl_turfbox.py — Authenticated crawler for https://demo.turfbox.in/admin/
Fetches all pages, forms, tables, buttons, and modals.
"""
import re
import json
from pathlib import Path
from urllib.parse import urljoin, urlparse
import httpx

BASE_URL = "https://demo.turfbox.in/admin/"
LOGIN_URL = "https://demo.turfbox.in/admin/login.php"

def clean_html(text: str) -> str:
    text = re.sub(r'<script.*?</script>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<style.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
    return text

def parse_page_structure(url: str, html: str) -> dict:
    cleaned = clean_html(html)
    
    # Title
    title_m = re.search(r'<title>(.*?)</title>', html, re.IGNORECASE)
    title = title_m.group(1).strip() if title_m else ""
    
    # Headers
    h1s = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<h1[^>]*>(.*?)</h1>', cleaned, re.IGNORECASE)]
    h2s = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<h2[^>]*>(.*?)</h2>', cleaned, re.IGNORECASE)]
    h3s = [re.sub(r'<[^>]+>', '', h).strip() for h in re.findall(r'<h3[^>]*>(.*?)</h3>', cleaned, re.IGNORECASE)]
    
    # Forms
    forms = []
    for form_match in re.finditer(r'<form([^>]*)>(.*?)</form>', cleaned, re.DOTALL | re.IGNORECASE):
        attrs = form_match.group(1)
        body = form_match.group(2)
        action_m = re.search(r'action=["\']([^"\']*)["\']', attrs, re.IGNORECASE)
        method_m = re.search(r'method=["\']([^"\']*)["\']', attrs, re.IGNORECASE)
        action = action_m.group(1) if action_m else ""
        method = method_m.group(1) if method_m else "GET"
        
        inputs = []
        for inp in re.finditer(r'<input([^>]*)>', body, re.IGNORECASE):
            inp_attrs = inp.group(1)
            name_m = re.search(r'name=["\']([^"\']*)["\']', inp_attrs, re.IGNORECASE)
            type_m = re.search(r'type=["\']([^"\']*)["\']', inp_attrs, re.IGNORECASE)
            id_m = re.search(r'id=["\']([^"\']*)["\']', inp_attrs, re.IGNORECASE)
            placeholder_m = re.search(r'placeholder=["\']([^"\']*)["\']', inp_attrs, re.IGNORECASE)
            if name_m or id_m:
                inputs.append({
                    "name": name_m.group(1) if name_m else "",
                    "type": type_m.group(1) if type_m else "text",
                    "id": id_m.group(1) if id_m else "",
                    "placeholder": placeholder_m.group(1) if placeholder_m else ""
                })
        
        selects = []
        for sel in re.finditer(r'<select([^>]*)>(.*?)</select>', body, re.DOTALL | re.IGNORECASE):
            sel_attrs = sel.group(1)
            sel_body = sel.group(2)
            name_m = re.search(r'name=["\']([^"\']*)["\']', sel_attrs, re.IGNORECASE)
            opts = [re.sub(r'<[^>]+>', '', o).strip() for o in re.findall(r'<option[^>]*>(.*?)</option>', sel_body, re.IGNORECASE)]
            selects.append({
                "name": name_m.group(1) if name_m else "",
                "options": opts[:10]
            })
            
        forms.append({
            "action": action,
            "method": method,
            "inputs": inputs,
            "selects": selects
        })
        
    # Table headers
    tables = []
    for tbl in re.finditer(r'<table([^>]*)>(.*?)</table>', cleaned, re.DOTALL | re.IGNORECASE):
        tbl_body = tbl.group(2)
        ths = [re.sub(r'<[^>]+>', '', th).strip() for th in re.findall(r'<th[^>]*>(.*?)</th>', tbl_body, re.IGNORECASE)]
        if ths:
            tables.append(ths)
            
    # Buttons
    buttons = []
    for btn in re.finditer(r'<button([^>]*)>(.*?)</button>', cleaned, re.DOTALL | re.IGNORECASE):
        btn_text = re.sub(r'<[^>]+>', '', btn.group(2)).strip()
        if btn_text and len(btn_text) < 50:
            buttons.append(btn_text)
            
    # Links
    links = []
    for a in re.finditer(r'<a\s+[^>]*href=["\']([^"\'#][^"\']*)["\'][^>]*>(.*?)</a>', cleaned, re.DOTALL | re.IGNORECASE):
        href = a.group(1).strip()
        link_text = re.sub(r'<[^>]+>', '', a.group(2)).strip()
        links.append((href, link_text))
        
    return {
        "url": url,
        "title": title,
        "h1s": h1s,
        "h2s": h2s,
        "h3s": h3s,
        "forms": forms,
        "tables": tables,
        "buttons": list(dict.fromkeys(buttons)),
        "links": links
    }

def main():
    out_dir = Path("scripts/crawled_pages")
    out_dir.mkdir(parents=True, exist_ok=True)
    
    client = httpx.Client(follow_redirects=True, timeout=20)
    print("[1/4] Authenticating with demo.turfbox.in/admin/login.php...")
    client.get(LOGIN_URL)
    login_resp = client.post(LOGIN_URL, data={"email": "7990045175", "password": "000000"})
    
    if "dashboard" not in str(login_resp.url) and "Dashboard" not in login_resp.text:
        print("[ERROR] Login failed!")
        return
        
    print(f"[SUCCESS] Logged in successfully: {login_resp.url}")
    
    # Collect all pages starting from dashboard
    visited = set()
    queue = ["dashboard.php"]
    
    # Also seed with known standard turfbox pages
    seed_pages = [
        "dashboard.php",
        "schedule.php",
        "calendar.php",
        "bookings.php",
        "booking_list.php",
        "payments.php",
        "offline_payment.php",
        "daily_register.php",
        "cash_register.php",
        "handover.php",
        "cash_handover.php",
        "expenses.php",
        "expense.php",
        "partner_profit.php",
        "partners.php",
        "reports.php",
        "bulk_slot.php",
        "bulk_rules.php",
        "coupons.php",
        "vouchers.php",
        "growth.php",
        "insights.php",
        "whatsapp.php",
        "whatsapp_logs.php",
        "grounds.php",
        "ground_management.php",
        "users.php",
        "staff.php",
        "settings.php"
    ]
    for p in seed_pages:
        if p not in queue:
            queue.append(p)
            
    crawled_data = []
    
    print("[2/4] Crawling admin pages...")
    while queue:
        page_rel = queue.pop(0)
        page_clean = page_rel.split("?")[0]
        if page_clean in visited or not page_clean.endswith(".php"):
            continue
            
        visited.add(page_clean)
        target_url = urljoin(BASE_URL, page_rel)
        
        try:
            r = client.get(target_url)
            if r.status_code == 200:
                print(f"  [200 OK] {page_clean} ({len(r.text)} bytes)")
                info = parse_page_structure(target_url, r.text)
                crawled_data.append(info)
                
                # Save raw HTML for reference
                safe_name = page_clean.replace(".php", "")
                (out_dir / f"{safe_name}.html").write_text(r.text, encoding="utf-8")
                
                # Extract any additional .php links in admin
                for href, text in info["links"]:
                    if ".php" in href and not href.startswith("http") and not href.startswith("logout"):
                        norm = href.split("?")[0]
                        if norm not in visited and norm not in queue:
                            queue.append(norm)
            else:
                print(f"  [{r.status_code}] {page_clean}")
        except Exception as e:
            print(f"  [ERROR] {page_clean}: {e}")
            
    print(f"[3/4] Total pages crawled: {len(crawled_data)}")
    
    # Write summary markdown spec
    spec_md = ["# TurfBox Admin Crawl Specification\n\nGenerated from live crawl of `demo.turfbox.in/admin/`.\n"]
    for page in crawled_data:
        p_name = Path(urlparse(page["url"]).path).name
        spec_md.append(f"## {p_name} — {page['title']}")
        if page["h1s"] or page["h2s"]:
            spec_md.append(f"**Headers:** {', '.join(page['h1s'] + page['h2s'])}")
        if page["tables"]:
            spec_md.append(f"**Table Columns:** {page['tables']}")
        if page["buttons"]:
            spec_md.append(f"**Buttons:** {', '.join(page['buttons'][:12])}")
        if page["forms"]:
            spec_md.append(f"**Forms:** {json.dumps(page['forms'], indent=2)}")
        spec_md.append("\n---\n")
        
    Path("Doc/TURFBOX_CRAWL_SPEC.md").write_text("\n".join(spec_md), encoding="utf-8")
    print(f"[4/4] Saved Doc/TURFBOX_CRAWL_SPEC.md and {len(crawled_data)} page snapshots in scripts/crawled_pages/")

if __name__ == "__main__":
    main()
