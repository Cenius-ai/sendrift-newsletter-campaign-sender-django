"""Live end-to-end smoke check against a running Sendrift server.

Usage:  python3 scripts/live_smoke.py [base-url]

The base URL can also come from ``SENDRIFT_BASE_URL`` (useful for a split deploy or a
remote preview); it defaults to the local development server.

Exercises the real HTTP surface: sign-in, list create, subscriber add, double opt-in
confirm, template create/preview, campaign compose/send, tracking pixel and click, and
queue scheduling. Prints a PASS/FAIL line per step and exits non-zero on failure. It is
not part of the pytest suite (that one uses the Django test client in-process).
"""
import http.cookiejar
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

DEFAULT_BASE_URL = "http://127.0.0.1:8000"
BASE = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.environ.get("SENDRIFT_BASE_URL", DEFAULT_BASE_URL)
).rstrip("/")
RUN_TAG = datetime.now().strftime("%H%M%S")
LIST_NAME = f"Live Check List {RUN_TAG}"
TEMPLATE_NAME = f"Live Check Template {RUN_TAG}"
CAMPAIGN_NAME = f"Live Check Campaign {RUN_TAG}"
SCHEDULED_NAME = f"Live Check Scheduled {RUN_TAG}"
print(f"Sendrift smoke check against {BASE}")
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
failures = []


def request(path, data=None):
    url = BASE + path
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        req = urllib.request.Request(url, data=body, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    else:
        req = urllib.request.Request(url)
    req.add_header("Referer", BASE + "/")
    try:
        response = opener.open(req)
        return response.status, response.read().decode("utf-8", "replace"), response.geturl()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace"), url


def token(html):
    match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
    return match.group(1) if match else ""


def check(label, condition, detail=""):
    if condition:
        print(f"PASS  {label}")
    else:
        failures.append(label)
        print(f"FAIL  {label} {detail}")


status, login_html, _ = request("/login/")
check("GET /login/ is 200", status == 200, status)
check("login card shows the demo hint", "Demo: cenius@cenius.ai / cenius" in login_html)

status, _html, final = request(
    "/login/",
    {
        "csrfmiddlewaretoken": token(login_html),
        "identifier": "cenius@cenius.ai",
        "password": "cenius",
    },
)
check("POST /login/ signs in", status == 200 and final.rstrip("/") == BASE, f"{status} {final}")

status, dashboard, _ = request("/")
check("GET / dashboard 200", status == 200, status)
check("dashboard shows seeded list", "Field Notes Weekly" in dashboard)
check("dashboard shows next scheduled", "Next scheduled" in dashboard)

status, lists_html, _ = request("/lists/")
check("GET /lists/ 200", status == 200, status)
list_id = re.search(r'href="/lists/(\d+)/"', lists_html).group(1)
status, detail, _ = request(f"/lists/{list_id}/")
check("GET list detail 200", status == 200, status)
check("detail shows subscribers", "Subscriber" in detail)

status, created, _ = request(
    "/lists/",
    {
        "csrfmiddlewaretoken": token(lists_html),
        "name": LIST_NAME,
        "description": "Created by the live smoke check.",
    },
)
check("POST /lists/ creates a list", status == 200 and LIST_NAME in created, status)
new_list_path = "/lists/%d/" % int(re.search(r"/lists/(\d+)/", created).group(1))

status, list_page, _ = request(new_list_path)
check("new list opens", status == 200 and "No subscribers yet" in list_page, status)
status, with_sub, _ = request(
    new_list_path + "subscribers/",
    {
        "csrfmiddlewaretoken": token(list_page),
        "email": "live.check@example.com",
        "name": "Live Check",
    },
)
check("POST adds a pending subscriber", status == 200 and "Pending" in with_sub, status)
confirm_path = re.search(r'href="(/confirm/[0-9a-f-]+/)"', with_sub)
check("pending row exposes a confirmation link", confirm_path is not None)
if confirm_path:
    status, confirm_card, _ = request(confirm_path.group(1))
    check(
        "confirmation link opens an explicit confirm page without opting in",
        status == 200 and "Confirm subscription" in confirm_card,
        status,
    )
    status, confirmed, _ = request(
        confirm_path.group(1), {"csrfmiddlewaretoken": token(confirm_card)}
    )
    check(
        "POST confirms the subscriber",
        status == 200 and "You're confirmed" in confirmed,
        status,
    )
    status, again, _ = request(confirm_path.group(1))
    check(
        "revisiting says already confirmed",
        status == 200 and "Already confirmed" in again,
        status,
    )

status, editor, _ = request("/templates/new/")
check("GET /templates/new/ 200", status == 200, status)
check("editor lists merge tags", "{{unsubscribe_url}}" in editor)
status, preview, _ = request(
    "/templates/preview/",
    {
        "csrfmiddlewaretoken": token(editor),
        "subject": "{{first_name}}, live check",
        "body": "Hi {{first_name}} on {{list_name}} — {{email}}",
    },
)
check(
    "POST /templates/preview/ resolves merge tags",
    status == 200 and "Marta" in preview and "{{first_name}}" not in preview,
    status,
)
status, saved_template, _ = request(
    "/templates/new/",
    {
        "csrfmiddlewaretoken": token(editor),
        "name": TEMPLATE_NAME,
        "subject": "{{first_name}}, live check",
        "body": "Hi {{first_name}},\n\nA live check for {{list_name}}.\n\nBye: {{unsubscribe_url}}",
    },
)
check(
    "POST /templates/new/ saves a template",
    status == 200 and "Live Check Template" in saved_template,
    status,
)
template_id = re.search(r'data-template-id="(\d+)"', saved_template).group(1)

status, compose, _ = request("/campaigns/new/")
check("GET /campaigns/new/ 200", status == 200, status)
list_pk = re.search(r"/lists/(\d+)/", new_list_path).group(1)
status, campaign_page, _ = request(
    "/campaigns/new/",
    {
        "csrfmiddlewaretoken": token(compose),
        "name": CAMPAIGN_NAME,
        "subscriber_list": list_pk,
        "template": template_id,
        "subject": "",
    },
)
check(
    "POST /campaigns/new/ creates a draft",
    status == 200 and CAMPAIGN_NAME in campaign_page,
    status,
)
check("draft shows send controls", "Send now" in campaign_page and "Schedule campaign" in campaign_page)
campaign_id = re.search(r"/campaigns/(\d+)/", campaign_page).group(1)

status, sent_page, _ = request(
    f"/campaigns/{campaign_id}/send-now/",
    {"csrfmiddlewaretoken": token(campaign_page)},
)
check(
    "POST send-now delivers the campaign",
    status == 200 and "Sent to 1 confirmed recipient" in sent_page,
    status,
)
check("sent campaign shows counters", "Recipients" in sent_page and "Opened" in sent_page)

message_link = re.search(r'href="(/campaigns/\d+/recipients/\d+/)"', sent_page)
check("recipient row exposes the message view", message_link is not None)
if message_link:
    status, message_page, _ = request(message_link.group(1))
    check("message view renders the merged message", status == 200 and "Live Check" in message_page, status)
    pixel = re.search(r'src="(/t/[0-9a-f-]+/open\.gif)"', message_page)
    open_action = re.search(r'action="(/t/[0-9a-f-]+/open/)"', message_page)
    click_action = re.search(r'action="(/c/[0-9a-f-]+/click/)"', message_page)
    check("message view includes the pixel", pixel is not None)
    check("message view includes the open-recording form", open_action is not None)
    check("message view includes the click form", click_action is not None)
    if pixel:
        status, _, _ = request(pixel.group(1))
        check("open pixel returns a GIF", status == 200, status)
    message_csrf = token(message_page)
    if open_action:
        status, after_open, _ = request(
            open_action.group(1), {"csrfmiddlewaretoken": message_csrf}
        )
        check("POST records the open", status == 200 and "Opened" in after_open, status)
    if click_action:
        status, _, final = request(
            click_action.group(1), {"csrfmiddlewaretoken": message_csrf}
        )
        check(
            "POST records the click and lands on the campaign",
            status == 200 and f"/campaigns/{campaign_id}/" in final,
            f"{status} {final}",
        )

status, detail_after, _ = request(f"/campaigns/{campaign_id}/")
check(
    "counters reflect the tracking events",
    "100.0% open rate" in detail_after and "100.0% click rate" in detail_after,
)

status, campaign_page2, _ = request(
    "/campaigns/new/",
    {
        "csrfmiddlewaretoken": token(detail_after),
        "name": SCHEDULED_NAME,
        "subscriber_list": list_pk,
        "template": template_id,
        "subject": "{{first_name}}, scheduled",
    },
)
scheduled_id = re.search(r"/campaigns/(\d+)/", campaign_page2).group(1)
when = (datetime.now() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
status, scheduled_page, _ = request(
    f"/campaigns/{scheduled_id}/schedule/",
    {"csrfmiddlewaretoken": token(campaign_page2), "scheduled_at": when},
)
check("POST schedule marks the campaign scheduled", status == 200 and "Scheduled" in scheduled_page, status)
status, queue_page, _ = request("/queue/")
check("queue lists the scheduled job", status == 200 and SCHEDULED_NAME in queue_page, status)
status, processed, _ = request("/queue/process/", {"csrfmiddlewaretoken": token(queue_page)})
check(
    "processing before the due time is refused readably",
    status == 200 and "No jobs were due" in processed,
    status,
)

status, _, _ = request("/lists/999999/")
check("unknown/foreign list id is 404", status == 404, status)

print("")
if failures:
    print(f"{len(failures)} FAILED: {failures}")
    sys.exit(1)
print("live check passed")
