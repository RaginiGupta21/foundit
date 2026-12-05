# FoundIt — Quick-start guide for participants

*Print this, paste it into your group chat, or point people to the in-app guide at **`/guide.html`** (it has screenshots, a 2-minute demo and an FAQ).*

## What is FoundIt?
A website where people post **lost** and **found** items. It compares reports (description, photo, place, date) and shows a ranked list of likely matches with the reasons. You do **not** need an account.

---

## I lost something
1. Open the site → **I lost something**.
2. Choose a category, give a short title, add a photo if you have one (a picture of the same model works).
3. Pick the nearest place and a rough date.
4. **Save your manage key** when it is shown. It is also stored in your browser.
5. Come back any time → **My reports** to see your **smart matches**. If one looks like yours, tap **This is mine** and answer the finder's question.

## I found something
1. Open the site → **I found something**.
2. Describe it, but **keep one detail secret** (the lock-screen picture, a sticker, what is inside).
3. Write a **verification question** about that detail, and its correct answer. Only you see the answer.
4. Give a **hand-over contact**. It is shown only to the person you approve.
5. In **My reports**, review any claims. Compare their answer with yours and approve only if you are convinced. Then hand the item over safely and mark it returned.

## I think a listing is mine
1. Open the found item → **This is mine**.
2. Answer the finder's question and leave a way to reach you (shown only to the finder).
3. Check your claim page (via **My reports**). When approved you will see the finder's contact.
4. Meet in a public place, then tap **I got my item back**.

---

## Reading a match score
The ring is the overall match (0–100%). The bars show each signal: **Description, Photo, Category, Place, Date**. Chips list the reasons. **High** ≥ 70%, **Medium** 50–69%, **Low** < 50%. It is a *similarity score, not a probability*; the secret question is what proves ownership.

## Stay safe
**Do:** meet in public or at the security desk · bring a friend · check the secret detail · keep your manage key private.
**Don't:** share OTPs, passwords or bank details · pay money to get an item back · post ID numbers or photos of ID cards · hand over without checking the answer.

## Privacy in one minute
No accounts · contact details are never public · photo location data is removed · ID cards/documents are never photographed or shown · reports expire after 90 days · you can delete yours any time · admins cannot see contact details.

## Want to try it first?
Open **`/guide.html#demo`** for a 2-minute guided demo. Everything you post there is marked **practice** and never mixes with real reports.

## FAQ (short)
* **Lost my manage key?** Check **My reports** in the same browser. If you cleared your browser and did not copy it, it cannot be recovered; close or let the report expire and post a new one.
* **No matches yet?** Matches appear when a found report exists. Check back; add a clearer photo, colour or brand.
* **Claim rejected?** The finder could not verify your answer. Re-check the details or look at other found items.

---

# For the pilot team

## Copy-paste message for the community WhatsApp group
> 📣 *Lost or found something on campus?* We're piloting **FoundIt** — post it in a minute, get ranked matches with reasons, and hand items over safely. No login needed, your phone number stays private until the owner is verified.
> 👉 [link]  ·  New? Try the 2-minute demo: [link]/guide.html#demo

## 10-minute onboarding session (hostel meeting, class, society)
| Min | What |
|---|---|
| 0–2 | Why: "How do you find lost things today?" (show of hands) |
| 2–5 | Live demo on a projector: report a found item → report the lost one → show the match and its breakdown |
| 5–7 | Show the secret-question idea and the privacy rules |
| 7–9 | Everyone scans the QR and posts one **practice** report |
| 9–10 | Where the found-items desk is, who to contact, how to give feedback |

## QR poster text
**Lost something? Found something?** Scan → report in 1 minute → get ranked matches. *No login. Your number stays private.* · Not sure how? Scan → **Guide**.

## Before you launch
* Run `python scripts/clear_demo.py` (or Admin → *Delete demo & practice data*) so the pilot starts clean.
* Tell people practice reports are fine, and that they are kept separate and deleted later.
* Put the guide link (`/guide.html`) on every poster and in every announcement.
