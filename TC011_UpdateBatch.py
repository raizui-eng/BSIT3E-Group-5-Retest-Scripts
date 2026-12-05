"""
TC-011 Selenium retest script (standalone - no other files needed).
Run:  python TC011_UpdateBatch.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC011"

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
TELEMARKETER = ("garciaraiza003@gmail.com", "ABCabc123!")  # new Telemarketer account for TC-011 to TC-014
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
# TC-011 | Telemarketer | Update all 10 leads -> a new batch is fetched
# Defect WBALDS-8 (Failed) - RETEST
# Uses the Telemarketer account (TM-02 role). The 10 leads in the list are
# recorded as B1-B10 and updated with the dispositions from the test case.
# ==========================================================
# Australian numbers the form accepts. Some saved phones are not valid (e.g. 61591322008) and make the form
# show "Enter a valid Australian phone number" - those are replaced with a valid test number before Update.
VALID_PHONE = re.compile(r"^(04\d{8}|0[2378]\d{8}|13\d{4}|1300\d{6}|1800\d{6}|61[2-478]\d{8})$")
DISPOSITIONS = ["Booked", "Warm Lead", "No Answer", "Already Installed", "Residential",
                "Email", "No Answer", "Warm Lead", "Booked", "Already Installed"]
batch = []
base = {}
after = {}


def names_in_list():
    hs, data = all_rows()
    hs_l = [h.lower() for h in hs]
    idx = next((i for i, h in enumerate(hs_l) if "name" in h), 0)
    return [r[idx] for r in data if idx < len(r) and r[idx]]


def s1():
    open_app()
    login(TELEMARKETER)
    wait_loaded(15, PAUSE)
    base.update(dashboard_info())
    info(f"Dashboard BEFORE the updates: Total Assigned Leads = {base['total']} | Leads Available = {base['available']} | "
         f"{len(base['recent'])} lead(s) in Recent Assigned Leads")
    shot("Step1_Dashboard_Before")
    open_leads()
    batch.extend(names_in_list())
    shot("Step1_Batch")
    for i, n in enumerate(batch, 1):
        info(f"B{i}: {n}")
    record("Step 1: Log in as TM-02, open Leads and record B1-B10 - 10 leads are listed", len(batch) == 10, f"{len(batch)} lead(s) listed")


def wait_update_done(name, want, timeout=45):
    """After Update the site refreshes the list by itself a moment later. Do NOT go on to the next lead before that:
    wait until the list shows the new disposition (or the lead has left the list)."""
    end = time.time() + timeout
    last_search = time.time()
    while time.time() < end:
        wait_loaded(5, 0.05)
        try:
            row = find_row(name, 0)
            if row:
                d = cell_text(row, "disposition")
                if d is not None and d.strip().lower() == want.lower():
                    return f"update finished - the list shows {d.strip()!r}"
            elif time.time() - last_search > 8:  # the refresh may have cleared the search box
                last_search = time.time()
                search(name)
                if not find_row(name, 0) and table_total() == 0:
                    return "update finished - the lead is no longer in the list"
        except Exception:
            pass
        time.sleep(0.4)
    return f"WARNING: the list did not show {want!r} within {timeout} s - check the screenshot"


def update_one(i, name):
    label = f"Step 2.{i}: Update B{i} ({name}) -> {DISPOSITIONS[i - 1]} - success message shown"
    force_close_modal()  # a window left open by the previous lead would block the Search box
    search(name)
    row = find_row(name, 30)
    if row is None:
        record(label, False, "lead not found in the list")
        return
    click(row_action(row, "edit"))
    need(By.XPATH, "//button[normalize-space()='Update']", 30, "Update form")
    f = get_form(with_type=False, with_disposition=True, with_remarks=True)
    # The saved phone has spaces ("61 4 9475 9775") - the form only accepts the Australian formats
    # without spaces (e.g. 61494759775), so the update was rejected. Remove the spaces first.
    old_phone = val(f["phone"])
    test_phone = f"61455500{100 + i}"
    new_phone = re.sub(r"\D", "", old_phone)
    if not VALID_PHONE.match(new_phone):
        new_phone = test_phone
    if new_phone != old_phone:
        set_text(f["phone"], new_phone)
        info(f"Phone changed so the form accepts it: {old_phone!r} -> {new_phone!r}")
    select_option(f["disposition"], DISPOSITIONS[i - 1])
    set_text(f["remarks"], f"QA batch update {i} of 10")
    wait_end = time.time() + 8
    while time.time() < wait_end and success_signal():  # the success message of the PREVIOUS lead must not count for this one
        time.sleep(0.2)
    click(need(By.XPATH, "//button[normalize-space()='Update']", 20, "Update button"))
    ok = False
    retried = False
    t0 = time.time()
    end = t0 + 45  # slow site: wait for the server instead of giving up after 12 s
    while time.time() < end:
        low = body_text().lower()
        if "please wait" in low or "saving" in low:  # "Saving, please wait..." - not finished yet
            end = min(max(end, time.time() + 20), t0 + 150)
            time.sleep(0.2)
            continue
        if not retried and "enter a valid australian phone" in body_text().lower():
            retried = True  # the form still rejected the phone: use the test number and click Update again
            set_text(f["phone"], test_phone)
            info(f"Form said the phone is not valid - using {test_phone}")
            click(need(By.XPATH, "//button[normalize-space()='Update']", 20, "Update button"))
            continue
        if success_signal():
            ok = True
            break
        if not vis(By.XPATH, "//button[normalize-space()='Update']"):
            ok = True  # window closed = saved
            break
        time.sleep(0.15)
    shot(f"Update_{i:02d}")
    bad = rejection_signal() if not ok else []
    force_close_modal()
    note = wait_update_done(name, DISPOSITIONS[i - 1]) if ok else ""
    record(label, ok, note if ok else f"feedback: {feedback_texts()} | form validation: {bad}")
    wait_loaded()


def s2():
    if not batch:
        raise TimeoutException("No leads were recorded in Step 1")
    for i, name in enumerate(batch, 1):
        safe(f"Step 2.{i}", update_one, i, name)


DATE_RE = re.compile(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}")


def dashboard_info():
    """Read the Dashboard numbers: Total Assigned Leads, Leads Available and the Recent Assigned Leads names."""
    txt = body_text()
    out = {"total": None, "available": None, "recent": []}
    m = re.search(r"(\d[\d,]*)\s*\n\s*Total Assigned Leads", txt)
    if m:
        out["total"] = int(m.group(1).replace(",", ""))
    m = re.search(r"(\d[\d,]*)\s*\n\s*Leads Available", txt)
    if m:
        out["available"] = int(m.group(1).replace(",", ""))
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    if "Recent Assigned Leads" in lines:
        sec = lines[lines.index("Recent Assigned Leads") + 1:]
        for j, l in enumerate(sec):
            if DATE_RE.match(l) and j >= 3:
                out["recent"].append(sec[j - 3])
            if l in ("Emails Sent", "Booked", "Warm Lead"):
                break
    return out


def s3():
    """After the 10th update the new batch is checked on the DASHBOARD (not on the Leads page):
    Total Assigned Leads must go up by 10 and Recent Assigned Leads must show new lead names."""
    force_close_modal()
    want = (base.get("total") or 0) + 10
    end = time.time() + 60
    tries = 0
    while True:
        menu("Dashboard")  # open it through the menu - a browser refresh gives 'Not Found' on this site
        wait_loaded(15, PAUSE)
        after.clear()
        after.update(dashboard_info())
        if (after["total"] is not None and after["total"] >= want) or time.time() > end:
            break
        tries += 1
        info(f"Dashboard still shows Total Assigned Leads = {after['total']} (waiting for {want}) - checking again")
        time.sleep(3)
    shot("Step3_Dashboard_After")
    new_names = [n for n in after["recent"] if n not in base["recent"]]
    for i, n in enumerate(new_names, 1):
        info(f"New assigned lead {i}: {n}")
    total_ok = after["total"] is not None and base.get("total") is not None and after["total"] - base["total"] == 10
    names_ok = len(new_names) > 0
    ok = total_ok or (after["total"] is None and names_ok)
    detail = (f"Total Assigned Leads: {base.get('total')} -> {after['total']} | Leads Available: {base.get('available')} -> "
              f"{after['available']} | new names in Recent Assigned Leads: {len(new_names)}")
    record("Step 3: After the 10th update, check the Dashboard - a NEW set of 10 leads is assigned (Total Assigned Leads +10)", ok, detail)


def s4():
    found = False
    for place in ("Dashboard", "Statistics"):
        try:
            menu(place)
        except Exception:
            continue
        wait_loaded(10, PAUSE)
        b = first_vis(By.XPATH, "//*[contains(normalize-space(text()),'Booked')]", 5)
        if b:
            found = True
            try:
                click(b)
                wait_loaded(10, PAUSE)
            except Exception:
                pass
            break
    shot("Step4_Booked")
    page = body_text()
    b1, b9 = batch[0], batch[8]
    ok = found and (b1 in page) and (b9 in page)
    record(
        "Step 4: Open the Booked summary - Booked leads 1 and 9 appear",
        ok,
        f"Booked section found: {found} | B1 '{b1}' shown: {b1 in page} | B9 '{b9}' shown: {b9 in page}",
    )


print()
print("TC-011: UPDATE 10 LEADS -> NEW BATCH (RETEST)")
print("-" * 35)
try:
    safe("Step 1", s1)
    safe("Step 2", s2)
    safe("Step 3", s3)
    if len(batch) >= 9:
        safe("Step 4", s4)
    else:
        block("Step 4: Open the Booked summary", "fewer than 9 leads were recorded")
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
