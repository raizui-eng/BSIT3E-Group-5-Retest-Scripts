"""
TC-006 Selenium retest script (standalone - no other files needed).
Run:  python TC006_AddLead.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC006"

# Pause (seconds) after every click / dropdown pick so you can follow what is happening.
# Raise it to slow the test down, lower it to speed it up.
PAUSE = 0.5

import os
import re
import time

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.support.ui import Select

# ==========================================
# TEST DATA (real site + real accounts)
# ==========================================
URL = "https://automaticleaddistribution.onrender.com/"
TELEMARKETER = ("raizagarcia2918@gmail.com", "ABCabc123!")
LEAD_GEN = ("brianpatrickbravo@gmail.com", "ABCabc123!")
TEAM_LEADER = ("bsit3e@gmail.com", "ABCabc123!")

# ==========================================
# BROWSER + RESULT TRACKING
# ==========================================
options = webdriver.ChromeOptions()
options.add_argument("--start-maximized")
driver = webdriver.Chrome(options=options)
driver.implicitly_wait(0)

results = []  # (step, True/False/None, detail)   None = BLOCKED / manual


def record(step, ok, detail=""):
    results.append((step, ok, detail))
    if ok is True:
        print(f"{step}.")
        if detail:
            print(f"      {detail}")
    elif ok is False:
        print(f"FAILED: {step}.")
        if detail:
            print(f"      {detail}")
    else:
        print(f"NOT EXECUTED / MANUAL: {step}.")
        if detail:
            print(f"      {detail}")


def info(msg):
    print("      " + str(msg))


def shot(name):
    try:
        os.makedirs("screenshots", exist_ok=True)
        driver.save_screenshot(os.path.join("screenshots", f"{TC_ID}_{name}.png"))
    except Exception:
        pass


def finish():
    line = "-" * 35
    label = f"{TC_ID[:2]}-{TC_ID[2:]}"
    passed = sum(1 for r in results if r[1] is True)
    failed = [r for r in results if r[1] is False]
    blocked = [r for r in results if r[1] is None]
    print()
    print(line)
    if failed:
        print(f"{label}: TEST FAILED")
        print(f"{len(failed)} of {len(results)} steps failed:")
        for step, ok, detail in failed:
            print(f" - {step}")
            if detail:
                print(f"     {detail}")
    elif blocked:
        print(f"{label}: TEST INCOMPLETE")
        print(f"{len(blocked)} step(s) not executed / manual:")
        for step, ok, detail in blocked:
            print(f" - {step}")
    else:
        print(f"{label}: TEST PASSED")
        print(f"All {passed} steps passed.")
    if failed and blocked:
        print(f"{len(blocked)} more step(s) not executed.")
    print(line)


# ==========================================
# GENERIC HELPERS
# ==========================================
JS_SET = (
    "const el=arguments[0];"
    "const s=Object.getOwnPropertyDescriptor(el.constructor.prototype,'value').set;"
    "s.call(el,arguments[1]);"
    "el.dispatchEvent(new Event('input',{bubbles:true}));"
)


def xp(t):
    """Safe XPath string literal."""
    if "'" not in t:
        return f"'{t}'"
    return "concat(" + ", \"'\", ".join(f"'{p}'" for p in t.split("'")) + ")"


def vis(by, sel):
    """Visible elements. An element that disappears while we look (page re-draw) is simply skipped."""
    out = []
    try:
        found = driver.find_elements(by, sel)
    except Exception:
        return out
    for e in found:
        try:
            if e.is_displayed():
                out.append(e)
        except Exception:
            pass
    return out


def first_vis(by, sel, timeout=10):
    end = time.time() + timeout
    while True:
        v = vis(by, sel)
        if v:
            return v[0]
        if time.time() >= end:
            return None
        time.sleep(0.1)


def need(by, sel, timeout=30, what=None):
    e = first_vis(by, sel, timeout)
    if e is None:
        raise TimeoutException(f"Not found: {what or sel}")
    return e


def click(el):
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except Exception:
        driver.execute_script("arguments[0].click();", el)
    time.sleep(PAUSE)


def set_text(el, text):
    """Clear a (React) input and type text. text='' leaves it empty."""
    dismiss_menus(2)  # an open dropdown list puts an invisible backdrop over the form
    clicked = False
    for _ in range(3):
        try:
            el.click()
            clicked = True
            break
        except Exception:
            dismiss_menus(3)
            time.sleep(0.2)
    if not clicked:
        driver.execute_script("arguments[0].focus();", el)
    el.send_keys(Keys.CONTROL, "a")
    el.send_keys(Keys.BACKSPACE)
    if el.get_attribute("value"):
        driver.execute_script(JS_SET, el, "")
    if text:
        el.send_keys(text)
        if el.get_attribute("value") != text:
            driver.execute_script(JS_SET, el, text)


def val(el):
    return el.get_attribute("value") or ""


def body_text():
    return driver.find_element(By.TAG_NAME, "body").text


def text_visible(text, timeout=0, exact=True):
    if exact:
        path = f"//*[normalize-space()={xp(text)}]"
    else:
        path = f"//*[contains(normalize-space(text()), {xp(text)})]"
    return first_vis(By.XPATH, path, timeout)


# ---------- slow-site helpers (the site is slow: wait for it instead of guessing) ----------
SPINNER_SEL = '.MuiCircularProgress-root, .MuiLinearProgress-root, [role="progressbar"], .MuiSkeleton-root'
MENU_SEL = 'ul[role="listbox"], .MuiMenu-root, .MuiAutocomplete-popper, .MuiPopover-root'
DASH_XPATH = "//*[translate(normalize-space(),'abcdefghijklmnopqrstuvwxyz','ABCDEFGHIJKLMNOPQRSTUVWXYZ')='DASHBOARD']"


def wait_loaded(timeout=30, settle=None):
    """Wait until the page has finished loading: document ready and no spinner / progress bar on screen."""
    end = time.time() + timeout
    time.sleep(PAUSE if settle is None else settle)
    while time.time() < end:
        try:
            ready = driver.execute_script("return document.readyState") == "complete"
        except Exception:
            ready = True
        if ready and not vis(By.CSS_SELECTOR, SPINNER_SEL):
            return True
        time.sleep(0.15)
    return False


def dismiss_menus(wait=5):
    """Close any open dropdown list (it leaves an invisible backdrop that blocks every click)."""
    end = time.time() + wait
    while time.time() < end:
        if not vis(By.CSS_SELECTOR, MENU_SEL):
            return True
        try:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        except Exception:
            pass
        time.sleep(0.2)
    for b in vis(By.CSS_SELECTOR, ".MuiBackdrop-invisible"):
        try:
            driver.execute_script("arguments[0].click();", b)
        except Exception:
            pass
    time.sleep(0.5)
    return not vis(By.CSS_SELECTOR, MENU_SEL)


def modal_backdrop():
    return vis(By.CSS_SELECTOR, ".MuiBackdrop-root:not(.MuiBackdrop-invisible)")


def force_close_modal(wait=10):
    """Make sure no pop-up window (Update Lead, Send An Email, ...) is left open."""
    dismiss_menus(3)
    end = time.time() + wait
    while time.time() < end and modal_backdrop():
        close_dialog()
        if not modal_backdrop():
            break
        try:
            ActionChains(driver).send_keys(Keys.ESCAPE).perform()
        except Exception:
            pass
        time.sleep(0.6)
        bd = modal_backdrop()
        if bd:
            try:
                driver.execute_script("arguments[0].click();", bd[0])
            except Exception:
                pass
            time.sleep(0.6)
    return not modal_backdrop()


def table_total():
    """Total number of rows from the table footer ('1-25 of 3342'). None if there is no such footer."""
    for t in vis(By.CSS_SELECTOR, ".MuiTablePagination-displayedRows, .MuiDataGrid-footerContainer"):
        m = re.search(r"of\s+([\d,]+)", t.text or "")
        if m:
            return int(m.group(1).replace(",", ""))
    return None


def wait_table_ready(timeout=45):
    """Wait until the table has really finished loading: rows are shown, or the table says it is empty."""
    end = time.time() + timeout
    last, stable = None, 0
    time.sleep(0.05)
    low = "translate(normalize-space(text()),'ABCDEFGHIJKLMNOPQRSTUVWXYZ','abcdefghijklmnopqrstuvwxyz')"
    empty_xp = (f"//*[contains({low},'no rows') or contains({low},'no data') or contains({low},'no record') "
                f"or contains({low},'no result') or contains({low},'no email') or contains({low},'no lead')]")
    while time.time() < end:
        wait_loaded(5, 0)
        n, total = len(rows()), table_total()
        empty = total == 0 or bool(vis(By.XPATH, empty_xp))
        if n > 0 or empty:
            stable = stable + 1 if (n, total) == last else 0
            last = (n, total)
            if stable >= 1:
                return True
        time.sleep(0.2)
    return False


# ---------- feedback / validation detection ----------
FEEDBACK_SEL = (
    '[role="alert"], .MuiAlert-root, .Mui-error, .Toastify__toast, .swal2-popup, '
    ".MuiSnackbar-root, .MuiSnackbarContent-root, .error, .error-message, "
    ".text-danger, .invalid-feedback"
)
SUCCESS_WORDS = ("success", "added!", "updated!", "saved!", "created!", "deleted!", "sent!", "has been")
ERROR_WORDS = ("unsuccess", "not ", "fail", "error", "invalid", "required", "wrong", "incorrect")


def is_success(t):
    t = t.lower()
    return any(w in t for w in SUCCESS_WORDS) and not any(b in t for b in ERROR_WORDS)


def feedback_texts():
    out = []
    for e in vis(By.CSS_SELECTOR, FEEDBACK_SEL):
        try:
            t = (e.text or "").strip()
        except Exception:  # the message disappeared while we read it
            continue
        if t and t not in out:
            out.append(t)
    return out


def invalid_fields():
    try:
        return driver.execute_script(
            "return Array.from(document.querySelectorAll('input:invalid, textarea:invalid, select:invalid'))"
            ".filter(e=>e.offsetParent!==null).map(e=>(e.name||e.type||'field')+': '+e.validationMessage);"
        )
    except Exception:
        return []


def rejection_signal():
    """Visible error text or HTML5 validation messages (success banners ignored)."""
    errs = [t for t in feedback_texts() if not is_success(t)]
    return errs + invalid_fields()


def success_signal():
    return [t for t in feedback_texts() if is_success(t)]


# ---------- app navigation ----------
def open_app():
    driver.get(URL)
    need(By.CSS_SELECTOR, 'input[type="email"]', 90, "Log-In page (site may be waking up)")
    print("Website opened.")


def dashboard_visible():
    return bool(vis(By.XPATH, DASH_XPATH))


def fill_login(email, pw):
    e = need(By.CSS_SELECTOR, 'input[type="email"]', 30, "Email field")
    p = need(By.CSS_SELECTOR, 'input[type="password"], input[data-qa-pw="1"]', 30, "Password field")
    # show the password on screen so the tester can see exactly what is typed
    driver.execute_script("arguments[0].setAttribute('type','text');arguments[0].setAttribute('data-qa-pw','1');", p)
    set_text(e, email)
    print("Email entered.")
    set_text(p, pw)
    print("Password entered.")


def click_login():
    click(need(By.XPATH, "//button[normalize-space()='Log In']", 30, "Log In button"))
    print("Log In button clicked.")


def login(account):
    fill_login(account[0], account[1])
    click_login()
    print("Waiting for Dashboard to load...")
    need(By.XPATH, DASH_XPATH, 90, "Dashboard after login")
    print("Login successful. Dashboard is displayed.")


def login_outcome(settle=6, timeout=18):
    """Returns ('dashboard'|'rejected'|'none', message)."""
    start = time.time()
    while time.time() - start < timeout:
        if dashboard_visible():
            return "dashboard", ""
        if time.time() - start >= settle:
            sig = rejection_signal()
            if sig:
                return "rejected", "; ".join(sig)
        time.sleep(0.5)
    return "none", ""


def sign_out():
    el = need(
        By.XPATH,
        "//*[normalize-space()='Sign Out' or normalize-space()='Sigm Out' or normalize-space()='Logout']",
        20,
        "Sign Out menu item",
    )
    click(el)
    need(By.CSS_SELECTOR, 'input[type="email"]', 30, "Log-In page after Sign Out")
    print("Signed out. Log-In page is displayed.")


def menu(name, timeout=30):
    path = f"//li[contains(@class,'ps-menuitem-root')][.//*[normalize-space()={xp(name)}]]"
    dismiss_menus(2)
    el = first_vis(By.XPATH, path, 5) or need(
        By.XPATH, f"//*[normalize-space()={xp(name)}]", timeout, f"menu '{name}'"
    )
    click(el)
    print(f"{name} opened.")
    wait_loaded()


def open_leads():
    menu("Leads")
    need(By.CSS_SELECTOR, 'input[placeholder="Search"]', 60, "Leads page Search box")
    wait_loaded()
    wait_table_ready(60)


def search(text):
    box = need(By.CSS_SELECTOR, 'input[placeholder="Search"]', 30, "Search box")
    set_text(box, text)
    print(f"Search term entered: {text!r}")
    wait_loaded()
    wait_table_ready(30)


# ---------- tables ----------
def rows():
    seen, out = set(), []
    for r in vis(By.CSS_SELECTOR, '[role="row"], tbody tr'):
        if r.id in seen:
            continue
        seen.add(r.id)
        if r.find_elements(By.CSS_SELECTOR, '[role="columnheader"], th'):
            continue
        if r.find_elements(By.CSS_SELECTOR, '[role="gridcell"], [role="cell"], td'):
            out.append(r)
    return out


def headers():
    return [h.text.strip() for h in vis(By.CSS_SELECTOR, '[role="columnheader"], th')]


def cells(row):
    return row.find_elements(By.CSS_SELECTOR, '[role="gridcell"], [role="cell"], td')


def cell_text(row, header_part):
    hs = [h.lower() for h in headers()]
    cs = cells(row)
    for i, h in enumerate(hs):
        if header_part.lower() in h and i < len(cs):
            return cs[i].text.strip()
    return None


def lead_name(row):
    return cell_text(row, "name") or (row.text.split("\n")[0].strip() if row.text else "")


def find_row(text, timeout=15):
    path = f"//*[@role='row' or self::tr][.//*[contains(normalize-space(.), {xp(text)})]]"
    return first_vis(By.XPATH, path, timeout)


def next_page_button():
    for b in vis(By.XPATH, "//button[@aria-label='Go to next page' or @aria-label='Next page' or @title='Next page']"):
        if b.is_enabled() and b.get_attribute("aria-disabled") != "true":
            return b
    return None


def all_rows(max_pages=60):
    """Collect (row_text_list_of_cells, headers) for every page."""
    data = []
    hs = headers()
    for _ in range(max_pages):
        for r in rows():
            data.append([c.text.strip() for c in cells(r)])
        nb = next_page_button()
        if not nb:
            break
        click(nb)
        wait_loaded(10, PAUSE)
    return hs, data


def row_action(row, kind):
    icons = {
        "edit": ["EditIcon", "EditOutlinedIcon", "ModeEditIcon", "ModeEditOutlineIcon", "CreateIcon"],
        "view": ["VisibilityIcon", "VisibilityOutlinedIcon", "RemoveRedEyeIcon"],
        "email": ["AttachEmailIcon", "EmailIcon", "MailIcon"],
        "delete": ["DeleteIcon", "DeleteOutlineIcon"],
    }
    for t in icons[kind]:
        found = row.find_elements(By.CSS_SELECTOR, f'svg[data-testid="{t}"]')
        if found:
            btn = found[0].find_elements(By.XPATH, "./ancestor::*[self::button or self::a or @role='button'][1]")
            return btn[0] if btn else found[0]
    for e in row.find_elements(By.CSS_SELECTOR, "button, a, [role='button']"):
        label = ((e.get_attribute("aria-label") or "") + (e.get_attribute("title") or "")).lower()
        if kind in label or (kind == "edit" and "update" in label) or (kind == "view" and "view" in label):
            return e
    raise TimeoutException(f"'{kind}' icon not found in the row")


def close_dialog():
    for t in ("Cancel", "Close", "CANCEL", "CLOSE"):
        b = vis(By.XPATH, f"//button[normalize-space()='{t}']")
        if b:
            click(b[0])
            time.sleep(0.8)
            return
    try:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    except Exception:
        pass
    time.sleep(0.8)


# ---------- form fields / MUI dropdowns ----------
def find_field(names=(), labels=(), timeout=15):
    end = time.time() + timeout
    while True:
        for n in names:
            v = vis(By.CSS_SELECTOR, f'input[name="{n}"], textarea[name="{n}"]')
            if v:
                return v[0]
        for l in labels:
            for lab in vis(By.XPATH, f"//label[starts-with(normalize-space(), {xp(l)})]"):
                fid = lab.get_attribute("for")
                if fid:
                    t = driver.find_elements(By.ID, fid)
                    if t and t[0].is_displayed():
                        return t[0]
                nxt = lab.find_elements(By.XPATH, "./following::*[self::input or self::textarea][1]")
                if nxt and nxt[0].is_displayed():
                    return nxt[0]
        if time.time() >= end:
            raise TimeoutException(f"Field not found: names={names} labels={labels}")
        time.sleep(0.4)


def find_combo(labels=(), names=(), timeout=10):
    end = time.time() + timeout
    while True:
        for n in names:
            for e in driver.find_elements(
                By.XPATH,
                f"//input[@name='{n}']/preceding-sibling::*[@role='combobox'] | //*[@name='{n}'][@role='combobox']",
            ):
                if e.is_displayed():
                    return e
        for l in labels:
            xpth = (
                f"//label[normalize-space()={xp(l)} or starts-with(normalize-space(), {xp(l)})]"
                "/following::*[@role='combobox'][1]"
            )
            v = vis(By.XPATH, xpth)
            if v:
                return v[0]
        allc = vis(By.CSS_SELECTOR, '[role="combobox"]')
        if len(allc) == 1:
            return allc[0]
        if time.time() >= end:
            raise TimeoutException(f"Dropdown not found: labels={labels} names={names}")
        time.sleep(0.4)


def combo_value(combo):
    if combo.tag_name == "input":
        v = val(combo).strip()
    else:
        v = (combo.text or "").replace("\u200b", "").strip()
    return "" if v.lower() == "choose one" else v  # "Choose one" is the empty choice


def select_option(combo, value):
    dismiss_menus(3)
    click(combo)
    opt = first_vis(
        By.XPATH,
        f"//li[@role='option'][@data-value={xp(value)} or normalize-space()={xp(value)}]",
        15,
    )
    if opt is None:  # fall back to a partial text match
        opt = first_vis(By.XPATH, f"//li[@role='option'][contains(normalize-space(), {xp(value)})]", 3)
    if opt is None:
        seen = [o.text.strip() for o in vis(By.CSS_SELECTOR, "li[role='option']")]
        dismiss_menus(4)  # never leave the list open - its backdrop would block every later step
        raise TimeoutException(f"Dropdown option not found: {value} (options seen: {seen[:12]})")
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", opt)
    click(opt)
    time.sleep(PAUSE)
    dismiss_menus(3)


def clear_combo(combo):
    """Try to un-select a dropdown value. Returns True if it is empty afterwards."""
    if combo.tag_name == "input":
        set_text(combo, "")
        return combo_value(combo) == ""
    dismiss_menus(3)
    click(combo)
    cand = vis(By.XPATH, "//li[@role='option'][@data-value='' or normalize-space()='Choose one' or normalize-space()='None']")
    if cand:
        click(cand[0])
        time.sleep(PAUSE)
        dismiss_menus(3)
        return combo_value(combo) == ""
    dismiss_menus(4)  # this dropdown has no empty choice: close the list so it cannot block the form
    return False


def safe(label, fn, *args):
    """Run a step; an unexpected exception is recorded as FAIL and the script keeps going."""
    try:
        return fn(*args)
    except Exception as e:
        shot("error_" + re.sub(r"\W+", "_", label)[:30])
        msg = str(e).strip().splitlines()[0] if str(e).strip() else ""
        record(label, False, f"{type(e).__name__}: {msg}")
        try:
            dismiss_menus(3)  # a failed step must not leave a dropdown open for the next one
        except Exception:
            pass
        return None


def block(label, reason):
    record(label, None, "NOT EXECUTED - " + reason)


# ==========================================
# LEAD FORM HELPERS (Add New Lead / Update Lead)
# ==========================================
TEXT_FIELDS = {
    "name": (["name", "leadname"], ["Lead Name", "Name"]),
    "phone": (["phonenumber", "phone"], ["Phone"]),
    "street": (["streetaddress", "street"], ["Street"]),
    "city": (["city"], ["City"]),
    "postcode": (["postcode"], ["Postcode"]),
    "email": (["emailaddress", "email"], ["Email"]),
    "remarks": (["remarks", "remark"], ["Remarks"]),
}


def get_form(with_type=True, with_disposition=False, with_remarks=False):
    f = {}
    for k, (n, l) in TEXT_FIELDS.items():
        if k == "remarks" and not with_remarks:
            continue
        f[k] = find_field(n, l, timeout=15)
    if with_type:
        f["type"] = find_combo(["Type"], ["type", "leadtype"])
    if with_disposition:
        f["disposition"] = find_combo(["Call Disposition", "Disposition"], ["calldisposition", "disposition"])
    return f


def read_form(f):
    out = {}
    for k, el in f.items():
        out[k] = combo_value(el) if k in ("type", "disposition") else val(el)
    return out


def apply_form(f, data, on_cannot_clear=None):
    """Set every field to data[k] (''= empty). Only touches fields whose value differs.
    Returns the (possibly re-fetched) form dict, or None when a dropdown could not be emptied."""
    for k in ("type", "disposition"):
        if k in f and k in data:
            want, cur = data[k], combo_value(f[k])
            if want == "" and cur != "":
                if not clear_combo(f[k]):
                    if on_cannot_clear:
                        f = on_cannot_clear()
                        if f is None:
                            return None
                    else:
                        return None
            elif want and cur != want:
                select_option(f[k], want)
    for k in f:
        if k in ("type", "disposition") or k not in data:
            continue
        if val(f[k]) != data[k]:
            set_text(f[k], data[k])
    return f


# ==========================================
# TEST
# ==========================================
# ==========================================================
# TC-006 | Lead Generation | Add a lead, saved and visible
# Defect WBALDS-4 (Failed) - RETEST
# Accounts: Lead Generation Specialist (add the lead) + Team Leader (verify)
# Phone is in Australian format with no spaces: 614XXXXXXXX
# ==========================================================
LEAD = {
    "name": "QA Test Cafe 201",
    "type": "Cafe",
    "phone": "61455500201",
    "street": "201 Sample Street",
    "city": "Wagga Wagga",
    "postcode": "2650",
    "email": "qa.test.cafe201@example.com",
}
EXPECTED_LABELS = ["name", "type", "phone number", "street address", "city", "postcode", "email address"]
KNOWN_TYPOS = ["neme", "phone nomber", "street adress", "enail address"]


def lead_row_visible(timeout=120):
    """The list loads slowly. Search ONCE and wait patiently - typing the search again every few seconds
    cancels the answer that is still on its way. Search again only after a long wait."""
    end = time.time() + timeout
    row = find_row(LEAD["name"], 45)
    while not row and time.time() < end:
        info("lead not listed yet (page may still be loading) - searching again...")
        wait_loaded()
        search(LEAD["name"])
        row = find_row(LEAD["name"], 40)
    return row


def s1():
    open_app()
    login(LEAD_GEN)
    menu("Add New Lead")
    need(By.NAME, "name", 30, "Add New Lead form")
    labels = [l.text.replace("*", "").strip().lower() for l in vis(By.CSS_SELECTOR, "label") if l.text.strip()]
    hay = " ".join(labels) + " " + " ".join((e.get_attribute("placeholder") or "").lower() for e in vis(By.CSS_SELECTOR, "input, textarea"))
    if not labels:
        hay = body_text().lower()
    missing = [x for x in EXPECTED_LABELS if (x not in labels if labels else x not in hay)]
    typos = [t for t in KNOWN_TYPOS if t in hay or t in body_text().lower()]
    has_submit = bool(vis(By.CSS_SELECTOR, 'button[type="submit"]'))
    shot("Step1_AddLeadForm")
    ok = not missing and not typos and has_submit
    detail = f"labels seen: {labels}"
    if missing:
        detail += f" | MISSING/MISSPELLED: {missing}"
    if typos:
        detail += f" | TYPOS STILL PRESENT: {typos}"
    if not has_submit:
        detail += " | Submit button not found"
    record("Step 1: Log in as LGS-01 and click Add New Lead - form shows Name, Type, Phone Number, Street Address, City, Postcode, Email Address, Submit (no typos)", ok, detail)


def s2():
    f = get_form()
    apply_form(f, LEAD)
    got = read_form(f)
    bad = {k: (got[k], LEAD[k]) for k in LEAD if got[k] != LEAD[k]}
    shot("Step2_FilledForm")
    record("Step 2: Enter the test data - all fields accept the data", not bad, f"mismatch (got, expected): {bad}" if bad else "")


def s3():
    click(need(By.CSS_SELECTOR, 'button[type="submit"]', 20, "Submit button"))
    ok = False
    end = time.time() + 60  # the save is slow: wait for the message instead of giving up after 20 s
    while time.time() < end:
        try:
            if text_visible("New lead added!", 0) or success_signal():
                ok = True
                break
            if invalid_fields():
                break
        except Exception:  # the message disappeared while we looked at it
            pass
        time.sleep(0.3)
    shot("Step3_Submit")
    record("Step 3: Click Submit - a success message is displayed", ok, "" if ok else f"feedback: {feedback_texts()}")
    try:
        end = time.time() + 15
        while time.time() < end and text_visible("New lead added!"):
            time.sleep(0.5)
        end = time.time() + 10
        while time.time() < end and vis(By.CSS_SELECTOR, ".MuiBackdrop-root"):
            time.sleep(0.5)
    except Exception:
        pass


def s4():
    open_leads()
    search(LEAD["name"])
    row = lead_row_visible()
    shot("Step4_Search")
    if not row:
        record("Step 4: Open Leads, search the lead and click View - lead appears in LGS-01's Leads list", False, "The lead did NOT appear in the Leads list")
        return
    click(row_action(row, "view"))
    wait_loaded(10, PAUSE)
    page = body_text()
    missing = [f"{k}={v}" for k, v in LEAD.items() if v not in page]
    shot("Step4_View")
    record(
        "Step 4: Open Leads, search the lead and click View - lead appears and View shows exactly the values entered",
        not missing,
        f"values not found in View: {missing}" if missing else "",
    )
    close_dialog()


def refresh_page(account):
    """Browser refresh. This site answers 'Not Found' when a page such as /LeadGenLeads is refreshed
    (the server has no route for it). When that happens, go back to the home page and carry on."""
    driver.refresh()
    notfound = False
    end = time.time() + 30
    while time.time() < end:
        if vis(By.CSS_SELECTOR, 'input[placeholder="Search"]') or vis(By.CSS_SELECTOR, 'input[type="email"]'):
            break
        txt = body_text().strip().lower()
        if "not found" in txt and len(txt) < 60:
            notfound = True
            break
        time.sleep(0.2)
    if notfound:
        shot("Refresh_NotFound")
        info(f"After the refresh the browser shows 'Not Found' ({driver.current_url}) - going back to the home page")
        driver.get(URL)
        end = time.time() + 90
        while time.time() < end and not (vis(By.CSS_SELECTOR, 'input[type="email"]') or dashboard_visible()):
            time.sleep(0.2)
    wait_loaded()
    if vis(By.CSS_SELECTOR, 'input[type="email"]'):
        info("Session ended after refresh - logging in again")
        login(account)
    return notfound


def s5():
    notfound = refresh_page(LEAD_GEN)
    if not vis(By.CSS_SELECTOR, 'input[placeholder="Search"]'):
        open_leads()
    search(LEAD["name"])
    row = lead_row_visible()
    shot("Step5_AfterRefresh")
    note = " | NOTE: the refresh itself showed a 'Not Found' page" if notfound else ""
    record("Step 5: Refresh the page and search again - the lead is still present", bool(row), ("" if row else "The lead is NOT present after refresh") + note)


def s6():
    if dashboard_visible() or not vis(By.CSS_SELECTOR, 'input[type="email"]'):
        sign_out()
    login(TEAM_LEADER)
    open_leads()
    search(LEAD["name"])
    row = lead_row_visible()
    shot("Step6_TeamLeader")
    if not row:
        record("Step 6: Sign out, log in as TL-01, open Leads and search the lead - TL-01 sees the lead with Assigned To empty", False, "TL-01 could NOT find the lead")
        return
    assigned = cell_text(row, "assigned")
    if assigned is None:
        rest = row.text
        for v in LEAD.values():
            rest = rest.replace(v, "")
        extra = re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", rest)
        ok, detail = (not extra), f"row text: {row.text!r} (could not read the 'Assigned To' column directly)"
    else:
        ok, detail = (assigned == ""), f"Assigned To = {assigned!r}"
    record("Step 6: Sign out, log in as TL-01, open Leads and search the lead - TL-01 sees the lead with Assigned To empty", ok, detail)


print()
print("TC-006: ADD NEW LEAD (RETEST)")
print("-" * 35)
try:
    safe("Step 1", s1)
    safe("Step 2", s2)
    safe("Step 3", s3)
    safe("Step 4", s4)
    safe("Step 5", s5)
    safe("Step 6", s6)
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
