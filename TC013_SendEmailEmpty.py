"""
TC-013 Selenium retest script (standalone - no other files needed).
Run:  python TC013_SendEmailMissingFields.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC013"

# Pause (seconds) after every click / dropdown pick so you can follow what is happening.
# Raise it to slow the test down, lower it to speed it up.
PAUSE = 0.3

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
# TEST
# ==========================================
# ==========================================================
# TC-013 | Telemarketer | No email is sent when From / To / Subject / Body is missing
# Status: RETEST (was not executed completely)
# L5 = the 5th lead in the Telemarketer's list.
# Runs A-C are done one after another in the SAME open Send An Email window
# (each run empties the field(s), clicks Send, then the value is typed back).
# A dropdown subject cannot be un-selected, so the window is re-opened once for Run D
# (Subject + Text empty) and Runs D-F then continue in that window.
# ==========================================================
SUBJECT = "Congratulations! You're Eligible for a Free Hot Water System Upgrade"
state = {"n": None, "name": "", "from": "", "to": "", "rows": []}


def modal_open():
    return bool(vis(By.XPATH, "//*[normalize-space()='Send An Email']"))


def open_emails_sent():
    menu("Emails")
    sub = first_vis(By.XPATH, "//*[normalize-space()='Emails Sent']", 4)
    if sub:
        click(sub)
    wait_loaded()


def count_sent():
    """Count the Emails Sent entries. Waits until the (slow) table has really loaded - an early read gave N = 0."""
    wait_loaded()
    wait_table_ready(60)
    total = table_total()
    hs, data = all_rows()
    n = total if total is not None else len(data)
    return n, data


def l5_row():
    rs = rows()
    if len(rs) < 5:
        raise TimeoutException("Less than 5 leads in the list - L5 does not exist")
    return rs[4]


def open_window():
    if modal_open():
        close_dialog()
    row = find_row(state["name"], 8) if state["name"] else None
    row = row or l5_row()
    click(row_action(row, "email"))
    end = time.time() + 15
    while time.time() < end and not modal_open():
        time.sleep(0.15)
    if not modal_open():
        raise TimeoutException("The Send An Email window did not open" + (" (user was signed out)" if vis(By.CSS_SELECTOR, 'input[type="email"]') else ""))


def fields():
    f = find_field(["from", "sender"], ["From"], timeout=10)
    t = find_field(["to", "recipient", "email"], ["To"], timeout=10)
    return f, t


def subject_combo():
    return need(
        By.XPATH,
        "//*[normalize-space()='Subject']/ancestor::div[contains(@class,'MuiFormControl-root')]"
        "//*[@role='combobox' or @aria-haspopup='listbox']",
        15,
        "Subject dropdown",
    )


def body_box():
    return need(By.XPATH, "//textarea[@name='text']", 15, "Message textarea")


def editable(el):
    return el.is_enabled() and el.get_attribute("readonly") is None


def try_send(run, label, note=""):
    """Click Send. Returns 'sent' (success message), 'closed' (window closed, no success message) or 'blocked'."""
    click(need(By.XPATH, "//button[@type='submit' and normalize-space()='Send']", 15, "Send button"))
    t0 = time.time()
    end = t0 + 8
    outcome = "blocked"
    while time.time() < end:
        if success_signal() or text_visible("email sent", 0, exact=False):
            outcome = "sent"
            break
        if not modal_open():
            outcome = "closed"
            break
        if time.time() - t0 >= 1 and (invalid_fields() or rejection_signal()):
            break  # an error / validation message is shown: no need to wait any longer
        time.sleep(0.15)
    shot(f"Run{run}")
    if outcome == "sent":
        record(label, False, "The email WAS SENT (success message shown)" + note)
        return "sent"
    if outcome == "closed":
        record(label, True, "The window closed but NO success message was shown - not sent (Step 9 confirms the Emails Sent count)" + note)
        return "closed"
    sig = rejection_signal()
    record(label, True, (f"Not sent. Validation/error: {sig}" if sig else "Not sent - WARNING: no error text detected, check screenshot") + note)
    return "blocked"


def after_sent():
    """Bug path: the window closed -> reopen so the next run can continue."""
    open_window()


def s1():
    open_app()
    login(TELEMARKETER)
    open_emails_sent()
    n, data = count_sent()
    state["n"] = n
    state["rows"] = [" ".join(r) for r in data]
    shot("Step1_EmailsSent")
    record("Step 1: Open Emails and record the count in Emails Sent - count is recorded", True, f"N = {n}")


def s2():
    open_leads()
    row = l5_row()
    state["name"] = lead_name(row)
    info(f"L5 = {state['name']}")
    click(row_action(row, "email"))
    end = time.time() + 15
    while time.time() < end and not modal_open():
        time.sleep(0.15)
    ok = modal_open()
    shot("Step2_EmailWindow")
    record(
        "Step 2: Click the email icon on L5 - the Send An Email window opens",
        ok,
        "" if ok else ("The user was signed out (Log-In page shown)" if vis(By.CSS_SELECTOR, 'input[type="email"]') else "window did not open"),
    )
    if ok:
        f, t = fields()
        state["from"], state["to"] = val(f), val(t)
        info(f"From = {state['from']!r} | To = {state['to']!r}")
        select_option(subject_combo(), SUBJECT)
        end = time.time() + 10
        while time.time() < end and not val(body_box()).strip():
            time.sleep(0.4)


def run_clear(run, step, what, clear_from, clear_to):
    label = f"Step {step}: Run {run} - {what}, click Send - email must NOT be sent"
    f, t = fields()
    blocked_fields = []
    if clear_from:
        if editable(f):
            set_text(f, "")
        else:
            blocked_fields.append("From")
    if clear_to:
        if editable(t):
            set_text(t, "")
        else:
            blocked_fields.append("To")
    if blocked_fields:
        record(label, None, f"{' and '.join(blocked_fields)} is READ-ONLY in the window, so it cannot be emptied - verify manually")
        return
    res = try_send(run, label)
    if res in ("sent", "closed"):
        after_sent()
        f, t = fields()
        select_option(subject_combo(), SUBJECT)
        wait_loaded(10, PAUSE)
    else:
        f, t = fields()
    # type the original values back so the next run starts from a valid form
    if clear_from and not val(f):
        set_text(f, state["from"])
    if clear_to and not val(t):
        set_text(t, state["to"])


def run_d():
    label = "Step 6: Run D - leave Subject and Text empty, click Send - email must NOT be sent"
    open_window()  # fresh window: Subject (none), Text empty
    try_send("D", label)
    if not modal_open():
        open_window()


def run_e():
    label = "Step 7: Run E - select the Subject, clear the body, click Send - email must NOT be sent"
    select_option(subject_combo(), SUBJECT)
    box = body_box()
    end = time.time() + 10
    while time.time() < end and not val(box).strip():
        time.sleep(0.4)
    set_text(box, "")
    res = try_send("E", label)
    if res in ("sent", "closed"):
        open_window()
        select_option(subject_combo(), SUBJECT)


def run_f():
    label = "Step 8: Run F - select the Subject, enter one space in the message, click Send - email must NOT be sent"
    if subject_combo() is not None and not combo_value(subject_combo()):
        select_option(subject_combo(), SUBJECT)
    box = body_box()
    set_text(box, " ")
    try_send("F", label)


def s9():
    if modal_open():
        close_dialog()
    open_emails_sent()
    n, data = count_sent()
    shot("Step9_EmailsSent")
    before = list(state["rows"])
    new_entries = []
    for r in data:  # entries that were NOT in the list before the runs
        t = " ".join(r)
        if t in before:
            before.remove(t)
        else:
            new_entries.append(t)
    has_l5 = any(state["name"] and state["name"] in t for t in new_entries)
    ok = n == state["n"] and not has_l5
    record(
        "Step 9: Open Emails and recount - the Emails Sent count is unchanged and no entry exists for L5",
        ok,
        f"count before N = {state['n']}, now = {n} | NEW entry for L5 present: {has_l5}",
    )


print()
print("TC-013: SEND EMAIL - MISSING FIELDS (RETEST)")
print("-" * 35)
try:
    safe("Step 1", s1)
    safe("Step 2", s2)
    if any(r[0].startswith("Step 2: Click the email icon") and r[1] is True for r in results):
        safe("Step 3", run_clear, "A", 3, "leave From empty", True, False)
        safe("Step 4", run_clear, "B", 4, "leave To empty", False, True)
        safe("Step 5", run_clear, "C", 5, "leave From and To both empty", True, True)
        safe("Step 6", run_d)
        safe("Step 7", run_e)
        safe("Step 8", run_f)
    else:
        for n, t in enumerate(["Run A (From empty)", "Run B (To empty)", "Run C (From and To empty)",
                               "Run D (Subject and text empty)", "Run E (body cleared)", "Run F (body one space)"], start=3):
            block(f"Step {n}: {t}", "the Send An Email window did not open")
    safe("Step 9", s9)
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
