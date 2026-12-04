"""
TC-005 Selenium retest script (standalone - no other files needed).
Run:  python TC005_ForgotPassword.py
Requires: pip install selenium  (Google Chrome installed)
"""

TC_ID = "TC005"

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
URL = "https://sortrleaddistribution-client.onrender.com/"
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
    try:
        return [e for e in driver.find_elements(by, sel) if e.is_displayed()]
    except Exception:
        return []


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
        t = (e.text or "").strip()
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
# TC-005 | Login | Forgot Password flow
# Defect WBALDS-3 (Failed) - RETEST
#
# !! This test REALLY CHANGES the password of FP_EMAIL (Run G) to NEW_PASSWORD.
# !! Use the account reserved as FP-01 (inbox must be accessible).
#    It uses leonardviojan@gmail.com: ABCabc123! -> ABCabc456!  (raizagarcia2918@gmail.com is NOT touched,
#    it keeps ABCabc123! so the other test cases can log in).
# The 6-digit code is read from the inbox by the tester: the script PAUSES and asks for it.
# ==========================================================
FP_EMAIL = "leonardviojan@gmail.com"   # dedicated Forgot-Password account (NOT the Telemarketer account)
FP_OLD_PASSWORD = "ABCabc123!"
UNREGISTERED = "unregistered.qa.user@example.com"
NEW_PASSWORD = "ABCabc456!"
WRONG_CODE = "000000"


def forgot_submit():
    for path in (
        "//button[@type='submit']",
        "//button[contains(normalize-space(),'Submit') or contains(normalize-space(),'Send') "
        "or contains(normalize-space(),'Reset') or contains(normalize-space(),'Continue') "
        "or contains(normalize-space(),'Next') or contains(normalize-space(),'Confirm') "
        "or contains(normalize-space(),'Change')]",
    ):
        b = first_vis(By.XPATH, path, 5)
        if b:
            click(b)
            return
    raise TimeoutException("Submit button of the Forgot Password page not found")


def reset_fields():
    pw = vis(By.CSS_SELECTOR, 'input[type="password"], input[data-qa-pw="1"]')
    for p in pw:  # show the passwords on screen so the tester can see what is typed
        driver.execute_script("arguments[0].setAttribute('type','text');arguments[0].setAttribute('data-qa-pw','1');", p)
    others = [
        i for i in vis(By.CSS_SELECTOR, "input")
        if (i.get_attribute("type") or "text") not in ("hidden", "checkbox", "radio", "submit", "button", "email")
        and i.get_attribute("data-qa-pw") != "1"
        and (i.get_attribute("type") or "text") != "password"
    ]
    code = None
    for i in others:
        blob = " ".join((i.get_attribute(a) or "") for a in ("name", "placeholder", "id", "aria-label")).lower()
        if "code" in blob or "confirmation" in blob:
            code = i
    if code is None and others:
        code = others[-1]
    if len(pw) < 2 or code is None:
        return None
    return pw[0], pw[1], code


def reset_form_shown(timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if reset_fields():
            return True
        time.sleep(0.2)
    return False


def email_box():
    return need(By.CSS_SELECTOR, 'input[type="email"], input[name="email"], input[type="text"]', 20, "Email field (Forgot Password page)")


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


def run_rejected(run, desc, email):
    label = f"Run {run} ({desc}) - error shown, no reset form"
    set_text(email_box(), email)
    forgot_submit()
    end = time.time() + 10  # continue as soon as an error shows (or the reset form opens)
    while time.time() < end and not (reset_fields() or rejection_signal() or page_error()):
        time.sleep(0.1)
    shot(f"Run{run}")
    if reset_fields():
        record(label, False, "The reset form was shown (expected: error, no reset form)")
        return
    sig = rejection_signal() or page_error()
    record(label, True, f"Error/validation: {sig}" if sig else "No reset form - WARNING: no error text detected, check screenshot")


def reset_submit(run, desc, new_pw, confirm_pw, code):
    f = reset_fields()
    if not f:
        raise TimeoutException("Reset form (New Password / Confirm Password / Confirmation Code) is not displayed")
    set_text(f[0], new_pw)
    set_text(f[1], confirm_pw)
    set_text(f[2], code)
    forgot_submit()
    end = time.time() + 12
    while time.time() < end:
        if success_signal() or (vis(By.CSS_SELECTOR, 'input[type="email"]') and not reset_fields() and vis(By.XPATH, "//button[normalize-space()='Log In']")):
            return "success", "; ".join(success_signal())
        time.sleep(0.5)
    sig = rejection_signal()
    return ("rejected", "; ".join(sig)) if sig else ("unchanged", "")


print()
print("TC-005: FORGOT PASSWORD (RETEST)")
print("-" * 35)
reset_ok = False
try:
    # ---- Step 1
    def s1():
        open_app()
        link = need(By.XPATH, "//*[contains(normalize-space(text()),'Forgot')]", 20, "Forgot Password link")
        click(link)
        email_box()
        shot("Step1_ForgotPage")
        record("Step 1: Open the application URL and click Forgot Password - Forgot Password page is displayed", True)

    safe("Step 1", s1)

    # ---- Steps 2-4  (runs A-C, no refresh between runs)
    safe("Step 2: Run A", run_rejected, "A", "email field empty", "")
    safe("Step 3: Run B", run_rejected, "B", "one space in email field", " ")
    safe("Step 4: Run C", run_rejected, "C", "email not registered", UNREGISTERED)

    # ---- Step 5  Run D
    def s5():
        global reset_ok
        set_text(email_box(), FP_EMAIL)
        forgot_submit()
        shown = reset_form_shown(25)
        shot("RunD")
        if shown:
            reset_ok = True
            record("Step 5: Run D - registered email opens reset form (New Password, Confirm Password, Confirmation Code)", True)
        else:
            record(
                "Step 5: Run D - registered email opens reset form (New Password, Confirm Password, Confirmation Code)",
                False,
                f"Reset form NOT shown. Message on page: {rejection_signal() or feedback_texts()}",
            )

    safe("Step 5: Run D", s5)

    steps_blocked = [
        "Step 6: Read the 6-character confirmation code in the inbox",
        "Step 7: Run E - empty New/Confirm Password with correct code is rejected",
        "Step 8: Run F - matching passwords with wrong code is rejected",
        "Step 9: Run G - matching passwords with correct code changes the password",
        "Step 10: Log in with the NEW password",
        "Step 11: OLD password no longer works",
    ]
    if not reset_ok:
        for s in steps_blocked:
            block(s, "the reset form did not open in Run D")
    else:
        code = ""

        def s6():
            global code
            print()
            code = input(f"   >> Open the inbox of {FP_EMAIL} and type the 6-character confirmation code: ").strip()
            record("Step 6: Read the 6-character confirmation code in the inbox", bool(re.fullmatch(r"[A-Za-z0-9]{6}", code)), f"code entered: {code}")

        safe("Step 6", s6)

        def s7():
            res, msg = reset_submit("E", "empty passwords", "", "", code)
            shot("RunE")
            record("Step 7: Run E - empty New/Confirm Password with correct code is rejected", res != "success", f"{res} {msg}")

        safe("Step 7: Run E", s7)

        def s8():
            res, msg = reset_submit("F", "wrong code", NEW_PASSWORD, NEW_PASSWORD, WRONG_CODE)
            shot("RunF")
            record("Step 8: Run F - matching passwords with wrong code (000000) is rejected", res != "success", f"{res} {msg}")

        safe("Step 8: Run F", s8)

        def s9():
            res, msg = reset_submit("G", "correct code", NEW_PASSWORD, NEW_PASSWORD, code)
            shot("RunG")
            record("Step 9: Run G - matching passwords with the correct code shows success and changes the password", res == "success", f"{res} {msg}")

        safe("Step 9: Run G", s9)

        def s10():
            if not vis(By.CSS_SELECTOR, 'input[type="email"]') or reset_fields():
                open_app()
            elif not vis(By.XPATH, "//button[normalize-space()='Log In']"):
                open_app()
            fill_login(FP_EMAIL, NEW_PASSWORD)
            click_login()
            wait_loaded()
            out, msg = login_outcome(settle=20, timeout=120)  # slow site: give the dashboard time to load
            shot("Step10_NewPassword")
            record("Step 10: Log in with the NEW password - dashboard is displayed", out == "dashboard", out + " " + msg)

        safe("Step 10", s10)

        def s11():
            if dashboard_visible():
                sign_out()
            fill_login(FP_EMAIL, FP_OLD_PASSWORD)
            click_login()
            out, msg = login_outcome()
            shot("Step11_OldPassword")
            if out == "dashboard":
                record("Step 11: Sign out and try the OLD password - must be rejected", False, "OLD password still works")
                sign_out()
            else:
                record("Step 11: Sign out and try the OLD password - must be rejected", True, msg or "rejected")

        safe("Step 11", s11)
    print()
    print(f"NOTE: if Run G succeeded, {FP_EMAIL} now uses the password {NEW_PASSWORD!r}.")
except Exception as error:
    record("Unexpected error", False, f"{type(error).__name__}: {error}")
finally:
    finish()
    input("\nPress Enter to close the browser...")
    driver.quit()
