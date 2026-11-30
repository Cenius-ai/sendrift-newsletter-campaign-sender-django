# Using Sendrift

A walk through the product exactly as it ships with the seeded demo workspace. Sign in as
`cenius@cenius.ai` / `cenius` first.

## 1. Look at the dashboard

`/` summarises the workspace: four totals (lists, subscribers, confirmed opt-ins, campaigns
sent), the next scheduled campaign and its queue time, the five most recent campaigns with
sent/open/click counts, opt-in health as a confirmed/pending/unsubscribed split, and the
engagement totals for every sent campaign.

A brand-new account sees an empty state instead: “Create your first list”, which links to
`/lists/`.

## 2. Grow a list

1. Open **Lists** in the left rail. The index shows each list with subscriber, confirmed
   and campaign counts, plus the create form on the right.
2. Open **Field Notes Weekly** (seeded). The rail on the left filters by status and
   searches by email; the table shows each subscriber with a status badge.
3. Add a subscriber with the form on the right. It is created as **pending** and the row
   shows a confirmation link such as `/confirm/3f1c…/` — no mail is sent, so the operator
   copies this link.
4. Open the link. You land on the public confirmation card, which asks you to press
   **Confirm subscription** — opening a URL on its own never changes anything. Pressing the
   button (a CSRF-protected POST) makes the subscriber **confirmed**, stamps
   `confirmed_at` and thanks them by name. Visit the same link again and it reports the
   address is already confirmed, without changing the timestamp.
5. Try a duplicate email on the same list: the form keeps what you typed and shows an
   inline error. The same address on a *different* list is allowed.

## 3. Write a template

1. Open **Templates** → **New template**.
2. Give it a name, a subject and a body. Click a merge tag chip
   (`{{first_name}}`, `{{email}}`, `{{list_name}}`, `{{unsubscribe_url}}`) to insert it at
   the cursor.
3. Press **Render preview** — the panel on the right reloads the message with sample values
   substituted, server-rendered.
4. Save. The editor stays open with a success message; the index shows the template with a
   “last updated” time.

## 4. Compose and send a campaign

1. Open **Campaigns** → **Compose campaign**.
2. Choose a list and a template, give the campaign a name, and optionally override the
   subject.
3. Save the draft. The campaign detail page previews the message with merge tags resolved
   against the first confirmed subscriber on that list.
4. Either:
   - **Schedule campaign** with a future datetime — the campaign becomes *scheduled* and a
     job appears on `/queue/`; or
   - **Send now** — the queue is processed immediately and the campaign becomes *sent*.
5. A list with no confirmed subscribers refuses both actions with a readable message, and
   scheduling in the past is rejected by the form.

## 5. Process the queue

`/queue/` lists every job with its scheduled time and status. **Process due jobs** delivers
jobs whose time has passed and reports how many are still waiting; running it early is not
an error, it just reports that nothing was due. The same work runs from a shell:

```bash
python3 manage.py process_queue
```

## 6. Watch engagement accumulate

1. Open a sent campaign (for example *Field Notes #34 — the flood meadows*). The tiles show
   recipients, opens, clicks, rates and the sent timestamp.
2. In the recipients table press **Open message**. The page renders the recipient's 1×1
   pixel image (a read-only asset endpoint) and the two actions an inbox would trigger:
   **Record open** and **Read the full issue**. Both are CSRF-protected POSTs, so nothing
   changes just by visiting the page.
3. Press **Record open**, then **Read the full issue** — the second lands you back on the
   campaign with the click recorded. The counters have moved. Press either action again as
   often as you like; the first touch is the only one recorded.

## 7. Clean up

Deleting a list asks for confirmation and names the subscribers and campaigns that go with
it. Deleting a template that a campaign uses is refused with an explanation.
