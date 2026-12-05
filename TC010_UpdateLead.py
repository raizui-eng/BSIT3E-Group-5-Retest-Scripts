"""
TC-010 Selenium retest script (standalone - no other files needed).
Run:  python TC010_UpdateLeadEmptyFields.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC010"

# Pause (seconds) after every click / dropdown pick so you can follow what is happening.
# Raise it to slow the test down, lower it to speed it up.
PAUSE = 0.4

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
TELEMARKETER = ("garciaraicanlas18@gmail.com", "Qa#Agent401!2026")  # created by TC-017 (raizagarcia2918@gmail.com has 15 leads)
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
# TC-010 | Telemarketer | Update is rejected when a field is cleared
# Defect WBALDS-7 (Failed) - RETEST
# L3 = the 3rd lead in the Telemarketer's list. The current values of its nine
# fields are read from the update form and used as the base values for every run.
# Runs A-I are done one after another on the SAME open update form
# (each run only changes the one field that must be empty, then clicks Update).
# Phone is in Australian format with no spaces: 614XXXXXXXX
# ==========================================================
ORDER = ["name", "type", "phone", "street", "city", "postcode", "email", "disposition", "remarks"]
LABELS = {"name": "Lead Name", "type": "Type", "phone": "Phone Number", "street": "Street Address", "city": "City",
          "postcode": "Postcode", "email": "Email Address", "disposition": "Call Disposition", "remarks": "Remarks"}
DEFAULTS = {"type": "Hotel", "phone": "61455500103", "street": "13 Sample Street", "city": "Sydney",
            "postcode": "2000", "email": "qa.test.lead003@example.com",
            "disposition": "Warm Lead", "remarks": "Customer asked for a callback on Friday."}
base = {}
L3_NAME = {"v": ""}


def digits(v):
    """Phone numbers must be entered without spaces: '61 2 5550 0103' -> '61255500103'."""
    return re.sub(r"\D", "", v or "")


VALID_PHONE = re.compile(r"^(04\d{8}|0[2378]\d{8}|13\d{4}|1300\d{6}|1800\d{6}|61[2-478]\d{8})$")
ph = {"swapped": False}


def good_phone(v, fallback):
    """Digits only AND a number the form accepts (it rejects e.g. 61591322008 with 'Enter a valid Australian phone number')."""
    d = digits(v)
    return d if VALID_PHONE.match(d) else fallback


def update_form_open():
    return bool(vis(By.XPATH, "//button[normalize-space()='Update']"))


def open_update_form():
    force_close_modal()
    wait_loaded()
    wait_table_ready(45)
    rs = rows()
    row = None
    if L3_NAME["v"]:
        row = find_row(L3_NAME["v"], 10)
    if row is None:
        if len(rs) < 3:
            raise TimeoutException("Less than 3 leads in the list - L3 does not exist")
        row = rs[2]
    click(row_action(row, "edit"))
    need(By.XPATH, "//button[normalize-space()='Update']", 20, "Update form")


def form():
    return get_form(with_type=True, with_disposition=True, with_remarks=True)


def click_update():
    click(need(By.XPATH, "//button[normalize-space()='Update']", 20, "Update button"))


def s1():
    open_app()
    login(TELEMARKETER)
    open_leads()
    rs = rows()
    if len(rs) < 3:
        raise TimeoutException("Less than 3 leads in the list - L3 does not exist")
    L3_NAME["v"] = lead_name(rs[2])
    info(f"L3 = {L3_NAME['v']}")
    open_update_form()
    f = form()
    cur = read_form(f)
    for k in ORDER:
        base[k] = cur.get(k) or (L3_NAME["v"] if k == "name" else DEFAULTS[k])
    _orig_phone = digits(base["phone"])
    base["phone"] = good_phone(base["phone"], DEFAULTS["phone"])  # valid number, so only the cleared field can cause a rejection
    ph["swapped"] = base["phone"] != _orig_phone
    if ph["swapped"]:
        info(f"Saved phone {_orig_phone!r} is not accepted by the form - using {base['phone']!r} for every run")
    shot("Step1_UpdateForm")
    record("Step 1: Open the update form for L3 - form is displayed with current values", True, f"base values: {base}")


def field_now(f, k):
    return combo_value(f[k]) if k in ("type", "disposition") else val(f[k])


def settle_form(data):
    """Do not click Update until EVERY field really holds the value it should. The form is read again every time
    (the page re-draws it when a field loses focus, which made the old element references 'stale')."""
    bad = []
    f = form()
    for _ in range(3):
        time.sleep(PAUSE)
        f = form()
        bad = [k for k in ORDER if k in f and k in data and field_now(f, k) != data[k]]
        if not bad:
            return True, [], f
        for k in bad:
            if k in ("type", "disposition"):
                if data[k] == "":
                    clear_combo(f[k])
                else:
                    select_option(f[k], data[k])
            else:
                set_text(f[k], data[k])
    return False, bad, f


def run_empty(run, field):
    label = f"Run {run}: leave {LABELS[field]} empty and click Update - update must be rejected"
    if not update_form_open():
        open_update_form()
    f = form()
    data = dict(base)
    data[field] = ""
    f2 = apply_form(f, data)
    if f2 is None:
        record(label, None, f"could not empty the {LABELS[field]} dropdown automatically - do this run manually")
        return
    ok_form, bad, f2 = settle_form(data)
    if not ok_form:
        record(label, None, f"could not set the fields as required before Update (still wrong: {bad}) - do this run manually")
        return
    if field not in ("type", "disposition"):
        try:
            f2[field].send_keys(Keys.TAB)  # leave the empty field so the page registers it
        except Exception:
            pass
    time.sleep(PAUSE)
    f2 = form()  # fresh elements: the page may have re-drawn the form
    if field_now(f2, field) != "":
        record(label, None, f"{LABELS[field]} is not empty before Update - do this run manually")
        return
    info(f"{LABELS[field]} is empty - clicking Update")
    click_update()
    outcome, msg = "rejected", ""
    t0 = time.time()
    end = t0 + 25  # slow site: give the server time to answer
    while time.time() < end:
        s = success_signal()
        if s:
            outcome, msg = "saved", "; ".join(s)
            break
        if not update_form_open():
            err = rejection_signal()
            outcome, msg = ("rejected", "; ".join(err)) if err else ("saved", "the update window closed with no error")
            break
        if time.time() - t0 >= 1.5 and rejection_signal():  # window still open + error shown = rejected
            break
        time.sleep(0.15)
    shot(f"Run{run}")
    if outcome == "saved":
        record(label, False, f"The update WAS SAVED even though {LABELS[field]} was cleared ({msg})")
    else:
        sig = msg or "; ".join(rejection_signal())
        record(label, True, f"Rejected: {sig}" if sig else "Rejected - WARNING: no error text detected, check screenshot")


def final_check():
    """Clean-up (not a test step): if a run wrongly saved a change, put the lead back to its original values."""
    # make sure the lead is back to its base values (a buggy 'saved' run may have changed it)
    if not update_form_open():
        open_update_form()
    f = form()
    cur = read_form(f)
    norm = lambda k, v: digits(v) if k == "phone" else (v or "")
    diff = {k: (cur[k], base[k]) for k in ORDER if norm(k, cur.get(k)) != norm(k, base[k]) and not (k == "phone" and ph["swapped"])}
    shot("Final_Check")
    if diff:  # clean-up only - it is NOT counted as a test step
        info(f"Clean-up: a run changed the saved lead {diff} - putting the original values back")
        apply_form(f, base)
        click_update()
        end = time.time() + 40
        while time.time() < end and update_form_open():
            time.sleep(0.5)
    elif update_form_open():
        close_dialog()


print()
print("TC-010: UPDATE LEAD - CLEARED FIELDS (RETEST)")
print("-" * 35)
try:
    safe("Step 1", s1)
    if base:
        for i, field in enumerate(ORDER, start=2):
            safe(f"Step {i}: Run {chr(64 + i - 1)}", run_empty, chr(64 + i - 1), field)
        safe("Final check", final_check)
    else:
        for i, field in enumerate(ORDER, start=2):
            block(f"Step {i}: Run {chr(64 + i - 1)} ({LABELS[field]} empty)", "the update form for L3 could not be opened")
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
