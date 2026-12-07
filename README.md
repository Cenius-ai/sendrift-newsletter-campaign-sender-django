# Sendrift Newsletter Campaign Sender — complete Django web application example app

This repository contains the complete source for **Sendrift Newsletter Campaign Sender**, an open-source web application built with Django. Sendrift is a self-hosted newsletter tool built with Django and server-rendered Django templates, run with `python manage.py runserver`. Everything Sendrift Newsletter Campaign Sender needs to run is here — code, seed data, install scripts. Apache-2.0-licensed — use Sendrift Newsletter Campaign Sender commercially, self-host it, or [remix Sendrift Newsletter Campaign Sender on cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django) to make it yours.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Django-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![Sendrift Newsletter Campaign Sender — web application](.github/media/poster.png)

![Sendrift Newsletter Campaign Sender demo — web application built with Django](.github/media/hero_flagship.gif)

📽 **[Demo video on cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django)** — the complete run-through · [MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="Sendrift Newsletter Campaign Sender web application screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="Sendrift Newsletter Campaign Sender web application screenshot 2"/> <img src=".github/media/shot-3.png" width="32%" alt="Sendrift Newsletter Campaign Sender web application screenshot 3"/>

## Features

- Email/password accounts
- Subscriber lists
- Subscribers and their status
- Double opt-in confirmation
- Reusable templates with merge tags
- Compose a campaign from a template
- Scheduled send queue with simulated delivery
- Open and click counters per campaign
- Dashboard summary

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Open the repo and you'll find a complete Django application (102 files). Top-level layout: `accounts/`, `core/`, `scripts/`, `sendrift/`, `static/`, `templates/`. `./install.sh` gets you from a fresh clone to a running instance with sample data in a single step. See [`INSTALL.md`](INSTALL.md) for complete setup instructions.

## Usage guide

A walk through the product exactly as it ships with the seeded demo workspace. Sign in as
`cenius@cenius.ai` / `cenius` first.

### 1. Look at the dashboard

`/` summarises the workspace: four totals (lists, subscribers, confirmed opt-ins, campaigns
sent), the next scheduled campaign and its queue time, the five most recent campaigns with
sent/open/click counts, opt-in health as a confirmed/pending/unsubscribed split, and the
engagement totals for every sent campaign.

A brand-new account sees an empty state instead: “Create your first list”, which links to
`/lists/`.

### 2. Grow a list

_Full guide: [`USAGE.md`](USAGE.md)_

## FAQ

### How do I run Sendrift Newsletter Campaign Sender on my own server?

It runs entirely on your own machine. Clone, run `./install.sh`, and follow [`INSTALL.md`](INSTALL.md) — the whole stack is in this repo, no external dependencies required.

### How do I make Sendrift Newsletter Campaign Sender my own brand?

Yes — and the easiest way is [remixing it on cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django): modifications made on the platform come with full rebrand and relicense rights over your derivative.

### Is it OK to ship Sendrift Newsletter Campaign Sender as part of a product?

The code is under the Apache-2.0 license, which allows commercial use without restriction. You can build, sell, and deploy it freely. Full text: [LICENSE](LICENSE).

### What technologies are in Sendrift Newsletter Campaign Sender's stack?

Sendrift Newsletter Campaign Sender is a Django application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include open and click counters per campaign.

### How can I customize Sendrift Newsletter Campaign Sender without editing code?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix Sendrift Newsletter Campaign Sender on the marketplace](https://cenius.ai/marketplace/p/sendrift-newsletter-campaign-sender?ref=gh&utm_campaign=sendrift-newsletter-campaign-sender-django) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
