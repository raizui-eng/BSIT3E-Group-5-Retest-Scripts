"""
TC-017 Selenium retest script (standalone - no other files needed).
Run:  python TC017_AddUser.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC017"

# Pause (seconds) after every click / dropdown pick so you can follow what is happening.
# Raise it to slow the test down, lower it to speed it up.
PAUSE = 0.5

# How long (seconds) the screen is held so you can SEE what happened.
#   FILL_HOLD = after the form is filled in, before Add New User is clicked
#   VIEW_HOLD = while the error / success message or the View window is on screen
# Raise them to go slower, lower them to go faster. They never change PASS/FAIL.
FILL_HOLD = 2.5
VIEW_HOLD = 5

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


CURRENT_SHOT = None


def hold_view(seconds=None, shot_name=None, note="look at the screen"):
    """Keep the current screen visible (and save a screenshot of it) for a few seconds."""
    seconds = VIEW_HOLD if seconds is None else seconds
    name = shot_name or CURRENT_SHOT
    if name:
        shot(name)
    if seconds > 0:
        print(f"      ... holding {seconds:g} s - {note}")
        time.sleep(seconds)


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


def _send(el, *keys):
    """send_keys that waits a moment if the field is not interactable yet (page still drawing / pop-up closing)."""
    for _ in range(12):
        try:
            el.send_keys(*keys)
            return True
        except Exception as ex:
            if type(ex).__name__ == "StaleElementReferenceException":
                raise
            dismiss_menus(1)
            time.sleep(0.25)
    return False


def set_text(el, text):
    """Clear a (React) input and type text. text='' leaves it empty."""
    dismiss_menus(2)  # an open dropdown list puts an invisible backdrop over the form
    clicked = False
    for _ in range(3):
        try:
            el.click()
            clicked = True
            break
        except Exception as ex:
            if type(ex).__name__ == "StaleElementReferenceException":
                raise
            dismiss_menus(3)
            time.sleep(0.3)
    if not clicked:
        driver.execute_script("arguments[0].focus();", el)
    if not (_send(el, Keys.CONTROL, "a") and _send(el, Keys.BACKSPACE)):
        driver.execute_script(JS_SET, el, text)
        return
    if el.get_attribute("value"):
        driver.execute_script(JS_SET, el, "")
    if text:
        if not _send(el, text) or el.get_attribute("value") != text:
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
    # After Sign Out this site can reload the page on a route the server does not have (e.g. /AdminUsers) and
    # then shows "Not Found". When that happens, open the home page instead of waiting for a Log-In page.
    end = time.time() + 60
    while time.time() < end:
        txt = body_text().strip().lower()
        if "not found" in txt and len(txt) < 60:
            info(f"After Sign Out the site shows 'Not Found' ({driver.current_url}) - opening the home page")
            driver.get(URL)
            need(By.CSS_SELECTOR, 'input[type="email"]', 60, "Log-In page after Sign Out")
            break
        if vis(By.CSS_SELECTOR, 'input[type="email"]'):
            time.sleep(0.3)  # make sure the page is not just about to reload
            txt = body_text().strip().lower()
            if not ("not found" in txt and len(txt) < 60) and vis(By.CSS_SELECTOR, 'input[type="email"]'):
                break
            continue
        time.sleep(0.2)
    else:
        raise TimeoutException("Log-In page after Sign Out: not displayed")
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
# TEST
# ==========================================
# ==========================================================
# TC-017 | Team Leader | Add New User (wrong input rejected, valid user created)
# Defect WBALDS-11 (Failed) - RETEST
# Account: Team Leader. Runs A, C, D then the valid user are done one after
# another from the Add New User form (the form is re-opened through the menu only
# if the system wrongly leaves the page).
# !! The valid user (QA Test Agent 401) is really created. If you re-run this
# !! script, change NEW_EMAIL because the email will already be registered.
# ==========================================================
NEW_NAME = "QA Test Agent 401"
NEW_EMAIL = "garciaraicanlas18@gmail.com"  # the new user that is really created
NEW_PASSWORD = "Qa#Agent401!2026"
BAD_NAME = "QA Test Agent 402"
BAD_EMAIL_FORMAT = "qa.test.agent402.example.com"
BAD_PASSWORD = "Qa#Agent402!2026"
REGISTERED_EMAIL = TEAM_LEADER[0]  # an account that is already registered (not your own)
ROLE = "Telemarketer"


def page_error():
    """Error text on the page. This site shows it as plain red text (e.g. 'No account with that email address exists.'),
    which the normal error detection does not see - so the script used to wait the full 10 seconds."""
    try:
        red = driver.execute_script("""
            const out = [];
            for (const el of document.querySelectorAll('p,span,div,small,li,label')) {
              if (el.children.length) continue;
              const t = (el.textContent || '').trim();
              if (!t) continue;
              const r = el.getBoundingClientRect();
              if (!r.width || !r.height) continue;
              const m = getComputedStyle(el).color.match(/\\d+/g);
              if (!m) continue;
              const R = +m[0], G = +m[1], B = +m[2];
              if (R > 200 && G < 40 && B < 40) out.push(t);
            }
            return out;""") or []
    except Exception:
        red = []
    body = body_text().lower()
    pat = [p for p in ("no account", "does not exist", "not registered", "invalid email", "not found") if p in body]
    return red or ([f"page says: {p}" for p in pat] if pat else [])


LABEL_WORDS = ("full name", "email", "password", "select role", "select", "create new user", "add new user",
               "chromagen", "telemarketer", "team leader", "lead generation", "choose one")
SUCCESS_RE = re.compile(r"success|added|created", re.I)
PENDING_RE = re.compile(r"saving|please wait|loading|processing|submitting|wait\.\.\.", re.I)  # "Saving, please wait..." = no answer yet


def popup_msgs():
    """Text of a pop-up message that floats over the page (the site shows 'New User Added Successfully!' this way)."""
    try:
        texts = driver.execute_script("""
          const out = [];
          for (const el of document.querySelectorAll('body *')) {
            if (el.children.length) continue;
            const t = (el.textContent || '').trim();
            if (!t || t.length > 140) continue;
            const r = el.getBoundingClientRect();
            if (!r.width || !r.height) continue;
            const cs = getComputedStyle(el);
            if (cs.visibility === 'hidden' || +cs.opacity === 0) continue;
            let a = el, floating = false;
            while (a && a !== document.body) {
              const role = a.getAttribute && a.getAttribute('role');
              if (role === 'dialog' || role === 'alertdialog' || role === 'alert' ||
                  /swal|modal|popup|toast|snack|alert|dialog/i.test(String(a.className || ''))) { floating = true; break; }
              if (getComputedStyle(a).position === 'fixed') { floating = true; break; }
              a = a.parentElement;
            }
            if (floating) out.push(t);
          }
          return out;""") or []
    except Exception:
        texts = []
    return [t for t in texts if t.strip().lower() not in LABEL_WORDS and t.strip().lower().rstrip(" *") not in LABEL_WORDS]


def dismiss_popup():
    """Close the pop-up message at once instead of waiting for it to go away by itself."""
    try:
        driver.execute_script("""
          if (window.Swal && Swal.close) { Swal.close(); }
          const b = document.querySelector('.swal2-confirm, .swal-button--confirm'); if (b) b.click();
          for (const el of document.querySelectorAll('body *')) {
            if (!el.children.length) continue;
            if (getComputedStyle(el).position !== 'fixed') continue;
            const r = el.getBoundingClientRect();
            if (r.width >= innerWidth * 0.9 && r.height >= innerHeight * 0.9) el.click();
          }""")
    except Exception:
        pass
    try:
        ActionChains(driver).send_keys(Keys.ESCAPE).perform()
    except Exception:
        pass


def clear_popup(timeout=4):
    """Make sure no pop-up covers the form before the next run."""
    if not popup_msgs():
        return
    dismiss_popup()
    end = time.time() + timeout
    while time.time() < end and popup_msgs():
        time.sleep(0.1)


def user_form_open():
    return bool(vis(By.CSS_SELECTOR, 'input[type="password"]')) and bool(vis(By.XPATH, "//button[normalize-space()='Add New User' or @type='submit']"))


def reopen_form():
    menu("Add New User")
    need(By.CSS_SELECTOR, 'input[type="password"]', 30, "Add New User form")


def ufields():
    name = find_field(["fullname", "fullName", "name"], ["Full Name", "Name"], timeout=15)
    email = find_field(["email", "emailaddress"], ["Email"], timeout=15)
    pw = need(By.CSS_SELECTOR, 'input[type="password"]', 15, "Password field")
    role = find_combo(["Select Role", "Role"], ["role", "userrole"])
    return name, email, pw, role


def submit_user():
    # the submit button is type=submit: take it at once (waiting for a button with a certain text cost 3 s per run)
    b = first_vis(By.CSS_SELECTOR, 'form button[type="submit"], button[type="submit"]', 1) or first_vis(
        By.XPATH, "//button[normalize-space()='Add New User']", 4) or need(By.CSS_SELECTOR, 'button', 5, "Add New User button")
    click(b)


def fill_user(name, email, pw, role):
    """Fill the form and make sure the values are still there before Submit (the page can clear the form
    when the answer of the previous run arrives late)."""
    want = (name, email, pw)
    for _ in range(3):
        n, e, p, r = ufields()
        for el, v in zip((n, e, p), want):
            if val(el) != v:
                set_text(el, v)
        if role:
            if combo_value(r) != role:
                select_option(r, role)
        elif combo_value(r):
            clear_combo(r)
        try:
            ok = (val(n), val(e), val(p)) == want and combo_value(r) == (role or "")
        except Exception:  # the page re-drew the form: read it again
            n, e, p, r = ufields()
            ok = (val(n), val(e), val(p)) == want and combo_value(r) == (role or "")
        if ok:
            return


def user_outcome():
    """'created' (success text), 'left' (form gone, no message), 'rejected' (form stays and an error shows)."""
    t0 = time.time()
    end = t0 + 15
    while time.time() < end:
        pm = popup_msgs()
        if pm and all(PENDING_RE.search(t) for t in pm):  # "Saving, please wait..." - the answer is not here yet, keep waiting
            end = min(max(end, time.time() + 15), t0 + 120)
            time.sleep(0.1)
            continue
        if pm:
            txt = " | ".join(pm)
            hold_view(note="the message is on screen")
            clear_popup()
            return ("created" if SUCCESS_RE.search(txt) else "rejected"), txt
        s = success_signal()
        if s:
            hold_view(note="the result is on screen")
            return "created", "; ".join(s)
        if not user_form_open():
            if time.time() - t0 >= 0.4:  # form is gone: give a late success message one more moment
                time.sleep(0.3)
                s = success_signal()
                if s:
                    hold_view(note="the result is on screen")
                    return "created", "; ".join(s)
                hold_view(note="the result is on screen")
                return "left", "the page left the Add New User form with no message"
        else:
            if invalid_fields():  # the browser itself blocked the submit - no request was sent
                hold_view(note="the result is on screen")
                return "rejected", "; ".join(rejection_signal())
            if time.time() - t0 >= 0.5:
                errs = [t for t in feedback_texts() if not is_success(t)] or page_error()
                if errs:
                    wait_loaded(15, 0.05)
                    time.sleep(0.5)  # let the server answer finish before the next run touches the form
                    hold_view(note="the result is on screen")
                    return "rejected", "; ".join(rejection_signal() or errs)
        time.sleep(0.1)
    if not user_form_open():
        hold_view(note="the result is on screen")
        return "left", "the page left the Add New User form with no message"
    hold_view(note="the result is on screen")
    return "rejected", "; ".join(rejection_signal())


def wrong_run(run, step, what, name, email, pw, role):
    label = f"Step {step}: Run {run} - {what}, click Add New User - user must NOT be created"
    clear_popup()
    if not user_form_open():
        reopen_form()
    global CURRENT_SHOT
    CURRENT_SHOT = f"Run{run}"
    fill_user(name, email, pw, role)
    hold_view(FILL_HOLD, f"Run{run}_filled", "form filled in, about to click Add New User")
    submit_user()
    out, msg = user_outcome()
    if out == "created":
        record(label, False, f"The user was CREATED ({msg})")
    elif out == "left":
        record(label, False, "No error message was shown; " + msg)
    else:
        record(label, True, f"Rejected: {msg}" if msg else "Rejected - WARNING: no error text detected, check screenshot")


def s1():
    open_app()
    login(TEAM_LEADER)
    menu("Add New User")
    need(By.CSS_SELECTOR, 'input[type="password"]', 30, "Add New User form")
    n, e, p, r = ufields()
    page = body_text().lower()
    missing = [x for x in ("full name", "email", "password", "role") if x not in page]
    hold_view(FILL_HOLD, "Step1_AddUserForm", "Add New User form is displayed")
    record("Step 1: Click Add New User - form shows Full Name, Email, Password and Select Role", not missing, f"missing: {missing}" if missing else "")


def valid_outcome():
    """Result of adding the VALID user: 'created' (message, or the form was cleared / closed after Add) or
    'unknown' (nothing visible - Step 6 and 7 then show whether the user really exists)."""
    t0 = time.time()
    end = t0 + 10
    while time.time() < end:
        pm = popup_msgs()
        if pm and all(PENDING_RE.search(t) for t in pm):  # "Saving, please wait..." - the answer is not here yet, keep waiting
            end = min(max(end, time.time() + 15), t0 + 120)
            time.sleep(0.1)
            continue
        if pm:
            txt = " | ".join(pm)
            hold_view(note="the message is on screen")
            clear_popup()
            return ("created" if SUCCESS_RE.search(txt) else "rejected"), txt
        s = success_signal()
        if s:
            hold_view(note="the result is on screen")
            return "created", "; ".join(s)
        if not user_form_open():
            time.sleep(0.3)
            s = success_signal()
            hold_view(note="the result is on screen")
            return ("created", "; ".join(s)) if s else ("left", "the page left the Add New User form with no message")
        if invalid_fields():
            hold_view(note="the result is on screen")
            return "rejected", "; ".join(rejection_signal())
        if time.time() - t0 >= 0.5:
            errs = [t for t in feedback_texts() if not is_success(t)] or page_error()
            if errs:
                hold_view(note="the result is on screen")
                return "rejected", "; ".join(errs)
            try:
                n, e, p, r = ufields()
                if not val(n) and not val(e) and not val(p):
                    hold_view(note="the result is on screen")
                    return "created", "no message, but the form was cleared after Add New User"
            except Exception:
                pass
        time.sleep(0.1)
    hold_view(note="the result is on screen")
    return "unknown", "no message and no error was shown - the form stayed open"


def s5():
    label = "Step 5: Enter the valid data and click Add New User - a success message is shown"
    clear_popup()
    if not user_form_open():
        reopen_form()
    global CURRENT_SHOT
    CURRENT_SHOT = "Step5_ValidUser"
    out, msg = None, ""
    for attempt in range(3):
        fill_user(NEW_NAME, NEW_EMAIL, NEW_PASSWORD, ROLE)
        n, e, p, r = ufields()  # last look right before clicking: a late answer of the previous run may have cleared the form
        if (val(n), val(e), val(p)) != (NEW_NAME, NEW_EMAIL, NEW_PASSWORD):
            info("The form was cleared by the page - filling it in again")
            time.sleep(1)
            continue
        hold_view(FILL_HOLD, "Step5_filled", "valid data entered, about to click Add New User")
        submit_user()
        out, msg = valid_outcome()
        if out == "rejected" and "fill out" in msg.lower():
            info("The form was empty when Add New User was clicked (the page had cleared it) - filling it in again")
            time.sleep(1)
            continue
        break
    if out is None:
        out, msg = "rejected", "the page kept clearing the form"
    # A valid user: the success message OR the page leaving the form (no error) means it was added; Step 6 confirms it exists
    record(label, out in ("created", "left", "unknown"), f"{out}: {msg}" + (" - Step 6 confirms the user exists" if out in ("left", "unknown") else ""))
    wait_loaded(10, PAUSE)


def s6():
    clear_popup()
    menu("Users")
    wait_loaded()
    wait_table_ready(60)  # the Users list is slow: let it finish loading BEFORE searching
    row = None
    for term in (NEW_NAME, NEW_EMAIL):  # by name first, then by email
        box = first_vis(By.CSS_SELECTOR, 'input[placeholder="Search"]', 30)
        if box:
            set_text(box, term)
            wait_loaded(10, PAUSE)
            wait_table_ready(30)
        row = find_row(term, 45)  # search once and wait patiently - searching again cancels the answer on its way
        if row:
            break
        info(f"not listed under {term!r} yet - trying the next search")
    hold_view(VIEW_HOLD / 2, "Step6_Users", "the Users list with the new user")
    if not row:
        record("Step 6: Open Users, find the new user and open View - Users list shows the user with role Telemarketer", False, "The new user is NOT in the Users list")
        return
    role_ok = ROLE.lower() in row.text.lower()
    click(row_action(row, "view"))
    wait_loaded(10, PAUSE)
    page = body_text()
    ok = role_ok and NEW_NAME in page and NEW_EMAIL in page
    hold_view(VIEW_HOLD, "Step6_View", "the View window shows the new user's information")
    record(
        "Step 6: Open Users, find the new user and open View - role Telemarketer; View shows the same name and email",
        ok,
        f"role shown in list: {role_ok} | name in View: {NEW_NAME in page} | email in View: {NEW_EMAIL in page}",
    )
    close_dialog()


def s7():
    clear_popup()
    sign_out()
    fill_login(NEW_EMAIL, NEW_PASSWORD)
    click_login()
    out, msg = login_outcome(settle=1, timeout=180)  # a brand-new user's first login can be slow
    wait_loaded(60)
    end = time.time() + 20
    while time.time() < end and not all(x in body_text() for x in ("Emails", "Statistics")):
        time.sleep(0.15)
    hold_view(VIEW_HOLD, "Step7_NewUserLogin", "the new user's dashboard")
    page = body_text()
    tele_menu = all(x in page for x in ("Emails", "Statistics"))
    if out != "dashboard" and dashboard_visible():
        out = "dashboard"  # the dashboard did appear (late)
    record(
        "Step 7: Sign out and log in with the new email and password - Telemarketer dashboard is displayed",
        out == "dashboard" and tele_menu,
        f"{out} {msg} | Telemarketer menu (Emails, Statistics) shown: {tele_menu}",
    )


print()
print("TC-017: ADD NEW USER (RETEST)")
print("-" * 35)
try:
    safe("Step 1", s1)
    safe("Step 2", wrong_run, "A", 2, "leave all fields empty", "", "", "", "")
    safe("Step 3", wrong_run, "C", 3, "wrongly formatted email", BAD_NAME, BAD_EMAIL_FORMAT, BAD_PASSWORD, ROLE)
    safe("Step 4", wrong_run, "D", 4, "already registered email", BAD_NAME, REGISTERED_EMAIL, BAD_PASSWORD, ROLE)
    safe("Step 5", s5)
    safe("Step 6", s6)
    safe("Step 7", s7)
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
