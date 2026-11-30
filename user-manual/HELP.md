# Orcanos Mail — Help

Orcanos Mail is your daily inbox review, customer memory and to-do list, built on your Gmail.
It **never sends email** and **never changes Gmail without your approval**.

**Your first day:**

1. [Sign in](#/help/signing-in) with Google.
2. Let the app [scan your mailbox](#/help/scanning-and-status-lights). After that it updates by itself.
3. Open [Review](#/help/review) every morning: one card per conversation, with a suggested action.
4. Look at [Insights](#/help/insights) for requests nobody answered and people you are waiting on.
5. Teach it how you work in the [Playbook](#/help/playbook).

Pick a page from the menu. Every screen also has a short hint at the top.

# Getting started

## Signing in

Double-click `run_dev.bat`, then click **Sign in with Google** and choose your Orcanos account.

- Google gives the app only your name and email address. Gmail is not touched by sign-in.
- Only the mailbox owner can sign in. You stay signed in for 30 days; **Sign out** is in Settings.
- `run_dev.bat demo` opens the demo mailbox instead. It has made-up data and needs no sign-in.

## Scanning and status lights

The top bar shows when your mail was last updated, for example *Updated 5 min ago*.

- **Scan now** brings in what changed since the last scan: new mail, replies, archived or relabelled conversations.
  It usually takes seconds. While it runs you see the progress; when it ends, the screen shows the new mail.
- The app also **updates by itself** every 15 minutes while it is running. If new mail arrives while you work, the
  top bar says *New mail arrived*. Click **Show** when you're ready (your ticked rows stay until then).
- The very first scan reads Sep 1, 2026 to today and takes longer. After a break of more than about a week, the app
  catches up by date.
- *Google asked to slow down* is normal: the scan waits as long as Google asks, then continues.
- **Connect Gmail** appears if the app has no Gmail access (or Google ended it). Click it and allow **read-only**
  access once. The app can read your mail; it cannot change or send anything.

### Status lights

Next to it are two lights. Click them to open Settings; point at one for details.

- **Gmail**: green = connected (the tooltip says what the app may do: read, write drafts, make approved changes; it never
  sends). Amber = demo mailbox. Red = not connected; use **Connect Gmail**.
- **Claude**: green = the AI is on, so Review summaries, topic briefs, knowledge pages and reply drafts are written by
  Claude. Red = no Claude API key, so plain summaries and templates are used. If Claude itself fails, that screen says so
  and falls back to plain text.

Advanced: `scan.bat` does the same from a command window (`scan.bat 2026-10-01` from a date, `scan.bat year 2026`).

## On your phone

Open the address that `run_dev.bat` shows next to **Phone** (your phone must be on the same Wi-Fi). Every screen works
at phone width.

Google sign-in works only on the computer itself. For the phone, set an access key before you start:
`set APP_ACCESS_KEY=<a long password>` and then `run_dev.bat` in the same window. On the phone, choose **Sign in with key**.

# Daily work

## Home

The first page. Choose **Today** or **This week** (Sunday to Saturday) at the top; it stays as you left it on this device.

At the top are **scorecards** (click one to go there) and **charts**; the lists follow.

- **Scorecards**: critical tasks, reminders and important emails in the chosen time; Inbox conversations of the last 14 days
  not in Handled; Overlooked and Waiting on them (from Insights, this year); tasks done and your median reply time in the
  last 7 days.
- **Next 7 days**: tasks due and reminders per day. **Mail per day**: real mail received and sent, last 14 days.
  **Open tasks by priority**. **Important emails: how long they wait**, whatever the Today / This week choice.
  Point at (or tap) a day for its numbers.

The lists:

- **Critical tasks**: open P1 tasks with no date or due in that time, and any task that is due or overdue. **Today** and
  **This week** set the due date (This week = Saturday). **Done** closes it. P1 tasks due later are counted next to *All tasks*.
- **Reminders**: dates from [Coming up](#/help/tasks-and-coming-up) that fall in that time.
- **Important emails**: Inbox mail of the last 14 days that still needs you and is P1, from a VIP, or starred. P1 and
  mail that arrived today are under Today, the rest under This week. Move one with **Today** / **This week**. If you don't
  get to it, it stays under Today. **Remove** takes it off Home until a newer email arrives.

Put any other conversation on Home with **Show on Home** on its page or on the open Review card. It leaves when you
reply or move it to Handled. An email that has a task on Home is listed only as the task. Nothing here changes Gmail.

## Review

1. Open **Review**. It shows today's Inbox mail (Eastern Time), one card per conversation, most urgent first.
   Pick **Last 7 days**, **Last 30 days**, **Last 90 days** or **All Inbox** for more, and a filter (Draft reply,
   Trash…) to see one action. Review remembers both on this device until you change them.
   Under the subject: who wrote, when, and **how long ago** (*Nov 23, 3:32 PM · 6 days ago*). It is the newest email
   still in the Inbox (not your own reply), in calendar days, Eastern Time: *today*, *yesterday*, *N days ago*.
2. Each card has a suggested action and the reason. Change it with the action menu if you disagree.
3. Tick the cards you want (or **Select all** to tick every one you see; with a filter on, only those), then
   **Review actions**. The preview lists every message that will change.
4. **Approve and run**. If a conversation changed in the meantime, it is skipped and suggested again.

### Actions

| Action | What happens in Gmail |
|---|---|
| Draft reply | An unsent draft in the thread. You send it from Gmail. |
| Follow up | A task in the app. No Gmail change. |
| Keep in Inbox | Nothing. Your choice is recorded. |
| Keep latest / handle earlier | Older messages get `0. Handled` and leave the Inbox. The newest stays. |
| Move to 0. Handled | Label `0. Handled`, removed from the Inbox. |
| Trash | Moved to Gmail Trash (recoverable for 30 days). |

**Keep latest only** (above the cards) cleans long conversations in one go: in every conversation shown, the newest email
stays in the Inbox and all older ones move to `0. Handled`, whoever wrote them and also from before the chosen dates. You
see the list and approve first. Each card keeps its suggested action; cards set to Handled or Trash are left out.
Gmail may show one row per email; Review shows one card per conversation (*8 in Inbox* on the card).

**Move to 0. Handled** and **Trash** work on your mailbox only after **Settings → Allow Gmail changes** (once) and the
**Allow live Gmail changes** switch. Until then, Review only suggests them. See [Safety](#/help/safety).

If you make a task from a conversation or set its priority, kind of work, owner or topic, a **Trash** suggestion changes
to **Keep in Inbox** by itself. You can still pick Trash yourself.

### Card summaries

Every card shows a short **topic** and one line on **what they want** or where it stands. With a Claude key, the AI
writes these for the cards on screen and saves them, so a conversation is summarised again only when a new email comes.
Without a key the app uses the first real sentence of the email. The app doesn't keep the text of junk (newsletters,
promotions), so their cards say why there is no summary.

### Reading a conversation

A conversation shows its newest email first. Click a sender's name to fold that email to one line, or use **Fold all** /
**Unfold all** above the emails.

### Conversation summary

Open a card (or a conversation) and the app shows **where it stands**: the status, what you need to do, who it waits on, a
summary, open items, key facts and a timeline. It also reads the emails quoted or forwarded inside, which you can read
under **Earlier emails inside this one**. The summary is saved. When a new email comes, only that email is added. If
someone forwards a conversation that is already summarised, that summary is reused.

### Mark as task

Open a card and click **Mark as task** to make a task in the app from the conversation. The card then shows **Task ✓**,
also after a refresh, and the link becomes **Open task ✓**: click it to open that task in **Tasks**. Clicking Mark as
task again never makes a second task.

### What it cost

A receipt, order, bill or payment shows what it cost and the card it went on
(💳 $4.99 · …4400; ↩ for a refund; *Bank* for a bank account). The app reads the order total or the amount charged /
due, not line items, savings or credits. Mail a person wrote (a colleague, or a conversation you answered) shows a charge
only when it names a card; a receipt from an automatic address counts even if you forwarded or answered it. Point at the chip to see the words it came from. New mail is read after every scan,
never mail older than 60 days.

A receipt or refund is suggested **Move to Handled**: nothing to answer. You still approve it. These keep their normal
suggestion instead:

- a bill that is still due, or a payment that failed
- mail from a VIP, customer, prospect, lead or partner
- a conversation with a task, or with a priority, kind of work, owner or topic you set
- a delivery or trip, or anything **My assistant** suggested
- a sender with a rule. To keep a sender's receipts in the Inbox, add a *keep* rule in **Playbook → Sender rules**.

## Priority and kinds of work

Open a Review card to see **Priority** and the **Handle** box. Nothing here changes Gmail.

- **Priority**: click ⚑ P1 High, P2 or P3 Low. It is saved at once. P1 always shows the ⚑ flag.
- **Kind of work**: a name for this type of work, e.g. *GE maintenance*.
- **Assign to**: who does it, e.g. *Nancy, Nikunj*. This creates (or updates) a task for them.
- **Topic**: link the conversation to a topic, e.g. *GE*. A new name creates the topic.
- **Remember for similar emails**: the app saves the kind of work with its sender domain and words
  (the `[TAG]` in the subject is filled in for you). The next matching email shows
  *Looks like GE maintenance · P2 · Nancy, Nikunj* with **Apply**. Edit or turn these off in **Playbook → Kinds of work**.

## Reply drafts

On a conversation, under **Reply as a draft**:

1. Choose **Reply** (the sender) or **Reply all** (everyone else on the latest message goes in Cc).
   To add more people, type in **Add To** or **Add Cc**: a name, part of an email, or **@** and a few letters shows
   matching people from People; pick one with ↑↓ and Enter (or click). A full address you type is added with Enter or a
   comma. Click × on a name to remove it. If text can't be added, it stays in the box with *Not added*. With **Reply
   all**, a person you add to To moves out of Cc. Up to 50 people in each box. Check the recipients in the preview.
2. Under *What should the reply say?* type what you want to answer, e.g. *Yes, Tuesday 10am works, I'll send the quote
   by Friday*. Click **Write the draft** (or Ctrl+Enter).
3. The AI writes the reply in your voice: your Playbook tone, your **How I write** lessons and what you taught it. It
   does not invent prices, dates or promises; anything you must decide shows as a [placeholder].
4. Edit the text, then **Save as Gmail draft**. You see the recipients and the text once more, then the draft goes into
   Gmail Drafts. **You send it from Gmail.** The app never sends.

On the **Review** list you can do the same in one go: tick *Draft reply* cards, type an instruction on each, then
**Review actions**. The AI writes every draft. **Edit the text right there** before you approve; what you
see is what is saved in Gmail. If you go **Back**, your edits are kept. Once a conversation has a reply
draft, Review suggests **Move to 0. Handled** for it.

On your own mailbox, first allow drafts once: **Settings → Drafts in Gmail → Allow drafts**. Google calls this
permission "Manage drafts and send emails", because no Google permission allows drafts alone. The app has no send code
at all. **Turn off drafts** removes the permission from the app.

**Cards: what the AI knows about who you write to.** Every person and company has a card with **About** (facts: who
they are, contract, history) and **How to work with them** (your standing instructions, e.g. *Write in Hebrew*, *Call
him Mike*, *Always copy their QA lead*, *Never promise dates*). Edit a card on the person's page, the company's page, or
in the side panel of any conversation (**Cards** for each person on it, **Company card** under Account); it saves when
you leave the box. **Write the draft** follows the cards of everyone the reply goes to, including people you add in
To / Cc, and their company's card.
**Review summaries** and **My assistant** (instructions Claude reads, not plain rules) use the cards too. A card alone
never makes the assistant act: that takes an instruction. A changed card shows in a summary after the next email.

**Teach as you go.** Every message in a conversation has **Teach**. On a message you wrote it is **Teach from what I
wrote**. After you save a draft, **Teach the AI from this reply** appears. Pick **How I write** for lessons about your
writing, e.g. *Never apologise for a delay; give the new date*. Every AI draft uses these lessons. See
[Teach the AI](#/help/teach-the-ai-and-knowledge-pages).

## Tasks and Coming up
**Tasks** lists what you made from Review and Insights (Mark as task, Follow up, Assign to). Nothing in Tasks changes Gmail.

**Tasks → Coming up** lists the days that need you: deliveries, meetings, due dates, bills, renewals and trips the app
found in your mail, plus reminders you add yourself. They are grouped by day (Today, Tomorrow, then by date). Each line
shows the date (a window like *Fri, Dec 4 – Tue, Dec 8* for a delivery), the time if there is one, the words around the
date, and a link to the email.

- **Add a reminder:** type what, pick the date (and *until* for a window, a time, a note) → **Add reminder**. On a
  Review card, **Remind me** adds one for that email.
- When the email is about money, the card shows the amount and the card used (💳 $4.99 · …4400), as in
  Review. No card in the email: only the amount shows.
- Each card says what the conversation is about, who wrote the email and to whom (names open the person), when it was
  written, and the words the date was found in.
- Colored labels next to the title are the conversation's **topics** (each topic keeps its color; click one to open it).
  **Add to topic** adds another.
- **Open email** opens the conversation here; **Open in Gmail** opens it in Gmail.
- **Make it a task** makes a task due that day (then **Open task ✓**). **Done** moves it to Done.
- **Not a reminder** hides one card. **More…** → **Change date or title**, or **Don't find payment dates from walmart.com**
  (stops that kind of date from that sender).
- **Find again** reads all your saved mail again (after Scan earlier mail). It removes dates that no longer count and
  brings back ones that do; what you marked **Not a reminder** stays hidden.

### Tasks on a conversation

**Tasks**, at the top of the right side, lists the conversation's tasks. Tick one when done, change its status or due date
(clear the date for no date), or type a new one and click **Add**. Click a title to open it in Tasks. **Other open tasks**
opens the list of the company's tasks from other conversations.

### How dates are found

After every scan the app reads new mail for a date with words next to it that say what happens (*arrives*, *meeting*,
*due*, *invoice*, *renews*, *flight*…). Dates in the past, long periods (*September through March*), quoted older emails,
and events or sales in newsletters are skipped. When a newer email moves the date, the old one goes away. A Review card
with a delivery or a trip shows its date (📦 Dec 4–Dec 8) and suggests *Keep in Inbox*, not a reply. Nothing is written
to Gmail or your calendar.


## Insights

- **Overlooked**: requests from outside that nobody on our side answered, ranked by customer type, urgency words, VIP,
  pings and age.
- **Waiting on them**: your own requests with no answer yet (see below).
- **Long or split**: conversations with too many messages, and topics split across several threads.
- **People**: how fast each person answers, how often you need to follow up, when they are most active, plus tips.
- **You**: your reply speed, after-hours and weekend sending, long emails, chasing.
- **Moved to Handled**: conversations whose newest email you moved to *0. Handled*. They leave Overlooked and Waiting;
  new mail in them brings them back. Newsletters are never counted as overlooked.

**Order by** (Overlooked, Waiting, Long): **Priority** puts your ⚑ P1 / P2 / P3 (set in Review → Handle) first, then VIPs,
then the list's own weight (how overlooked, days waiting, messages); **Newest** / **Oldest** go by the last email. The
choice is remembered on this device. A VIP is whoever wrote (Overlooked, Long) or whoever you wrote to (Waiting); the card
shows a *VIP* tag. Topics split across several threads stay at the end of Long or split.

Every card shows its Gmail labels. Starred mail shows **which star** — Blue star, Red bang, Green check, Purple
question… — with Gmail's own icon and colour, here and on Review cards and Topics. The same **star icon** shows next to the email everywhere it is listed: Coming up, Tasks, Search, customers, people and the conversation. It follows Gmail after each scan. On Overlooked, Waiting and Long cards you can **Comment** (shown on the card and the
conversation), **Remove** (see and **Restore** under *Removed*), **Add to topic**, **Make a task** or **Mute sender**.
None of these changes Gmail.

**Move to Handled** (Overlooked) does change Gmail, after you approve. Click it to see the exact change, then **Approve and
move**: the emails you received that are still in the Inbox, and the newest one even if archived, get *0. Handled* and
leave the Inbox. The card then moves to *Moved to Handled without a written reply*. It needs **Allow Gmail changes** and the
**Allow live Gmail changes** switch in Settings. **Remove** only hides the card in that list; Gmail stays as it is, and a
new email does not bring it back. A card can show *0. Handled* and still be listed: the label is on an earlier email, and
the newest one is not handled yet.

After **Make a task**, the card shows a *Task ✓* tag and **Open task ✓**, kept after a refresh.

### Add a person with @

In a **Comment** (here) or in the **Teach AI** box, type **@** and a few letters of a name, email or company, then pick
from the list (↑ ↓ and Enter or Tab, or click; Esc closes it). It adds *@Name <email>* to your text. It only searches your
own People list: no Claude call, no cost, and nobody is notified.

### Waiting on them

A conversation is listed when:

- the newest email in it is yours,
- it asks for something: a question mark, or words such as *can you*, *could you*, *please*, *let me know*, *send*,
  *confirm*, *any update*, *when*, *need*,
- and nobody has answered for **3 days** or more.

Each card shows whom you asked, how many days you have waited, what you asked and how many emails you sent in a row
without an answer. With **Order by → Priority**, your P1 / P2 / P3 and VIPs come first, then the longest wait. Mark it done by moving the conversation to *0. Handled*, or **Remove** it.
**Not included yet:** emails to colleagues at your own company. Only people outside it are tracked.

## Search

Type words, or ask a question. Filters: `from:` `account:` `before:2026-06-01` `after:2026-01-01`.

- **Smart** matches any word (and word starts) *and* emails that mean the same thing in other words, merged into one list.
- **Exact** needs every word.
- **By meaning** finds emails about the same thing even when they share no words (e.g. *price increase* finds
  *new rates for next year*). Such results carry a *similar meaning* tag.

Search by meaning runs on the server itself; no email text is sent anywhere. The first time, it learns all your mail in
the background (about 18 minutes for ~8,500 emails); after that only new mail, a second or so per scan. Turn it off in
**Settings → Search by meaning** to search by words only.

# Customers and people

## Customers and People

Built from your mail: every organization by email domain, every person by address. Open an organization for its people,
tasks and the full history by year. Mark a person **VIP** and add a note on how to deal with them.

### Company name, logo and website

Customers shows each company's name, logo and website next to its email domain. The app reads them from the company's own
website for every company that has a type. For an unsorted company, open it and click **Get name and logo from the
website**. There you can also type the name or the website yourself; what you type stays.

### Change anything about a person

Open them from People. You can edit their name, company (pick one or type a new one), role, relationship (e.g. *decision
maker*), phone, notes and VIP.

- **Type** is customer, prospect, partner, contractor, supplier, colleague, investor, advisor, personal or other. Left
  on *Auto*, the type follows the company (a supplier/vendor company makes its people suppliers; your own domain makes
  them colleagues).
- **Email addresses**: add another address. **Split out** turns an address into its own person, and its mail goes with it.
- **Same person?** merges a duplicate into this person.
- On a company you can set its type, owner, *since* and the email domains that belong to it.
- **Your own company types**: in any Type list pick **+ New type…** (e.g. *Distributor*, *Reseller*) and say which
  built-in type it *works like*, so junk, VIP and priority rules treat it the same. **Rename a type…** in the same
  list renames one of your types everywhere; its companies stay in it. Two types cannot have the same name, and built-in
  types cannot be renamed. Customers → **Types…** also renames, changes or deletes them; a deleted type's companies go
  back to the built-in type.
  You must choose *works like*: mail from a customer, prospect, lead, partner or former customer is not filed as junk
  automatically (your own junk rules still win). For expenses, shopping or services, choose **Supplier**. Types made before 0.1.21
  started on **Partner** unless you changed it; check them in **Types…**.

None of this changes Gmail.

### Company types: suggested, you decide

Unsorted companies get a suggested type (open **To check**). **Accept**, change or ✕ it, or **Accept all**. Click
**How it decides…** to see the rules and to write your own instructions:

- **Your instructions** come first. A line with a domain and a type (*fireflies.ai is a supplier*) applies at once.
  Everything else (*our customers are medical device companies*) is read by Claude.
- Only mail from **people at that company** counts (and yours to them). A colleague's message or a meeting-notes bot in
  the same thread says nothing about them.
- **Mostly automatic mail** (noreply@, notifications, bots) and nobody there writes → *Supplier* (a tool you use) or
  *Newsletter*.
- **Customer / Prospect** needs a person there and you both writing, plus words like licenses, validation, PO, renewal
  (customer) or demo, quote, pilot (prospect). A company that doesn't look medical / life-science needs much more.
- **Ask Claude** reads the rest with the same rules and your instructions. It runs in the background, so you can leave
  the page. After changing your instructions, **Ask Claude again** re-reads every unsorted company (your ✕ answers stay).
- **✕** means *not this type*. Another type can still be suggested. The app remembers your last ✕ for each company.

Marking a company as **Customer** makes its people VIP (while the *customer companies* VIP rule is on) and keeps its
newsletters and automatic mail out of junk. Mail in Spam or Trash, and mail your own sender rules call junk, is still junk.

### LinkedIn and profiles

- **LinkedIn**: paste their profile link, or let the app find it — it reads the link from their emails (only a link with part of their name in it), and
  a profile run keeps the link it finds. A link you typed (or cleared) is never changed by the app. **Find on LinkedIn**
  opens a LinkedIn search for their name and company in your browser.
- **Write profile** (external people): Claude searches the public web — LinkedIn as search results show it, their
  company site, news — and adds what your mail shows, then writes *Who they are, Background, Their company, With us,
  Talking points*. Check the links before you rely on it. Claude gets their name, company, email domain, role, the number and dates
  of your emails and recent subjects, never the email text. The cost shows in Usage.
- **People → Profiles** writes profiles for many at once: VIPs, leads (people at prospect / lead companies) or both,
  skipping anyone profiled in the last 90 days. Write one profile on a person page first: the cost shown
  comes from what your profiles have really cost. Keep the page open while it runs; **Stop** ends it after the current person.

The app never logs in to LinkedIn or reads linkedin.com itself.

## My assistant

**My assistant** (menu) does work for you after every scan. Write what you want in plain words, one instruction at a
time, for example:
- *A customer asked me something and nobody answered in 2 days: make me a P1 task*
- *Mail from Fireflies: move to Handled*
- *Anyone who writes about an audit or a CAPA: P1, assign to Nancy*

While you type, it shows how it reads the sentence (*I read it as: When … → …*). Clear sentences run as plain rules,
which are free. If it can't read the sentence, Claude reads your new mail for that instruction, up to your **daily
cap** (set it on the same screen; $0 = plain rules only). **Add and do it now** follows it at once on recent mail.

Plain rules look at the last 14 days. Claude looks at the last 3 days, up to 30 conversations a run, each once until it
changes. The cap is checked before each call, so the last call can go a little over; it starts again at midnight UTC. Up
to three words the plain rules don't know are ignored, so check the *I read it as* line. If you choose *Plain rules* for a
sentence they can't read, the instruction does nothing and says so.

What it does by itself: makes tasks, sets priority and owner, marks a sender VIP, sets the type of an unsorted company.
It never overrides what you set. Gmail steps (Handled, Trash, Keep, Draft reply) only show on the Review card as *Your
assistant: "…"*. You approve them there as usual. It never sends email.

Automatic mail (an SMS service, notices) is normally left alone. An instruction that says *Trash* and is read by Claude
also looks at automatic mail in your Inbox, and can only suggest Trash for it. VIPs, customers, prospects, leads, partners,
keep rules and conversations you wrote in are left out.

**What the assistant did** lists every action with the instruction and the reason. Click **Undo** (or **Dismiss** for a
Review step). That instruction does not do it again there; another instruction, or the same one deleted and added
again, can. Undo leaves a priority or owner you changed since, and cancels a task rather than deleting it. A Review
suggestion ends when a newer email arrives in the conversation. *Newsletters* means any bulk mail, so it can include
bills: check those cards before you approve. **Change** an instruction to reword it or to choose *Plain rules* or
*Claude*. **Ideas** suggests instructions, some learned from what you do by hand.

## VIP rules

Playbook → **VIP rules** makes people VIP by themselves.

- Write who matters in your words (*Everyone at GE and all customers, plus any CEO*) and click **Understand**. The app
  shows the rules it understood and who each one would make VIP. Click **Add** on the ones you want.
- Or add a rule by kind: one company, an email domain, role words, a company type, or *people I write to often*.
- The app suggests rules of its own (the companies you talk with most, for example), each with the reason. Click **Add**
  or **No**.

Rules apply at once, to new people after every update, and when you change a company's type: mark GE as a customer on
**Customers** and its people become VIP. Each VIP shows why. If you set someone by hand, your choice wins. **Let the
rules decide** gives them back to the rules. Nothing here changes Gmail.

## People dashboard

Charts from your kept mail (junk left out) for 3 months, 12 months, this year, last year or all time:

- **Emails per month**, from them and from you. Months before your scan started are shaded *Not scanned*: they hold only
  older messages of conversations that are still going. **Scan earlier mail** (under the chart) reads them from Gmail,
  read-only.
  - Choose 3, 6, 12 or 24 more months, then **Start (read-only)**. If an update is running, it starts by itself afterwards.
  - It runs in the background: you can leave the page. Progress shows under the chart and at the top.
  - It stops if the app closes or the computer sleeps. Start it again: conversations already saved are skipped.
  - If some conversations could not be read, the start date does not move. Scan again to retry them.
- **Where most interaction is**: companies and people, ranked.
- **When**: weekday × hour.
- **VIP vs not VIP** and **internal vs external**.
- **By relationship type**: contractors, suppliers, customers and the rest.
- **How long emails are**: total and average words, theirs and yours.

Mail you send counts for everyone on To and Cc.

### Scorecards and reports

**Scorecards** rank people and companies. The score runs 0–100: how recent the last mail is (40), how much mail there
is (30) and how two-way it is (30). Strong is 70+, weak is under 40. **Export CSV** downloads the people scorecards.

**Reports** list:

- **Going cold**: VIPs and regular contacts with no mail for 30 days.
- **They write, I hardly answer**.
- **Rising**: contacts whose mail is clearly up lately.
- **Make VIP?**: your busiest contacts not marked VIP.
- **Companies without a type**.

The numbers are saved, so the dashboard opens instantly. It shows *Saved … ago*, and says when mail or people changed
since. **Refresh** recounts only the conversations that changed and rebuilds the charts only if something did.
Otherwise it says *Already up to date*.

# Teach the app

## Playbook

The Playbook is where you teach the app how you work.

- **Sender rules**: for an email address, domain or subject words, choose *junk*, *keep*, *important*, *handled* or
  *trash*. Your rules beat the built-in guesses.
- **Pages**: tone and style, how to treat emails, spam and noise, important people. Edit freely; every save keeps the
  old version.
- **Kinds of work**: what you saved with *Remember for similar emails* (see
  [Priority and kinds of work](#/help/priority-and-kinds-of-work)).
- **VIP rules**: see [VIP rules](#/help/vip-rules).
- **How I reply**: see [How I reply](#/help/how-i-reply).
- **Taught the AI**: everything you taught, see [Teach the AI](#/help/teach-the-ai-and-knowledge-pages).
- **Export** to Markdown files, **Import** sender rules (preview first).

### How sender rules apply

A new or changed rule (or VIP mark) also re-applies to the mail already saved. No new scan is needed. To run it again
yourself, use **Apply rules to saved mail**. Mail that a rule turns from junk back into kept is read again from Gmail
(read-only), because its text was not saved.

Review always uses your current rules, even before the re-check ends: a *keep* rule means that sender's mail is never
suggested for Trash. A *trash* rule also keeps that sender out of Insights, People and search.

## Teach the AI and knowledge pages

**Teach AI** is on any email in Review and on the conversation page. Tell the AI what something is in your own words,
e.g. *Ask Paul is our AI assistant…*. The dialog first shows what the app already knows: your earlier teaching, a
learned topic, and how many emails mention it. **Save** keeps it (every edit is versioned).

- **What to put:** what a name or term means (a product, customer, project, person, internal word), or with **How I
  write**, how you write replies.
- **What it does:** terms go into AI topic briefs and analyses that mention them. *How I write* lessons go into every AI draft.
- **What it doesn't do:** it never moves, keeps or trashes mail, and it doesn't change the Review suggestions. To keep a
  sender's mail in the Inbox, or to mark it as junk, add a **Playbook → Sender rules** rule, e.g. *domain `fireflies.ai`
  → keep*.

### Knowledge pages

**Add sources (files, web) →** opens the term's **knowledge page**.

1. Write your notes there. The AI trusts them most.
2. Add sources: a local file, a folder (only the files that mention the term, unless you untick it), or a web page.
   HTML, Markdown, text, Word, PowerPoint and PDF are read; the app never changes them.
3. **Write the knowledge page** has the AI explain it: what it does, problems it solves, who it is for, how it works,
   pricing, why it is better, proof, where it stands today, questions people ask.

Every point shows where it came from: [n] opens the email or web page; on a file it shows the path. Recent emails that
name the term are used only for *where it stands today*. **Learn again** re-reads every source. Edit the page freely;
old versions are kept.

To open a page later, click the term under Playbook → **Taught the AI**, or use **Teach AI** again; the dialog links to
the page. Your notes and the knowledge page go into every AI brief, analysis and draft that mentions the term, and win
over the emails when they disagree. It never changes Gmail.

## How I reply

Playbook → **How I reply** shows what the app learned from the mail you sent:

- how much of the mail to you you answer, and how fast,
- how long your replies are, your usual greeting and sign-off,
- by audience (customers, colleagues…) and by person,
- *why* you answer (for example: mail with a question vs without, To you vs Cc).

**Learn my style** sends a sample of your replies (up to 60, each with the email it answers) to Claude. It saves your
style as *How I write* lessons: one overall and one per audience. AI drafts then write like you, in the style for the
person you are answering. Edit or delete the lessons under **Taught the AI**. It never changes Gmail.

## Topics

A topic gathers the conversations about one thing (a deal, a customer issue, a visa case).

- **Create** one from words, or from a conversation with **Add to topic**. Words in "quotes" must appear as a phrase;
  common words like *re* or *fwd* are ignored. **Rename** the topic (next to its name; Enter saves, Esc cancels) or **Change words** any time.
  *M&A* and *M A* are two topics; a name already used is refused. Old names are not kept; **Take out** a conversation that does not belong.
  A topic with no words connects nothing until you add words or conversations. **Remove word matches** drops the
  words but keeps the conversations you added by hand; **Delete topic** is at the top of the topic page.
- **On a conversation**, the **Topics** card in the side panel lists the topics you added it to: open one, **Take out**, or
  **Add to topic**. You stay on the email and can add it to several topics; **Done** closes the list. A topic that gathers
  the email only by its words is not listed there. **New topic** with a name that exists adds to that topic and keeps its
  words and category. With a Claude key, creating a new topic writes its brief (a paid call).
- A new topic with a name that exists adds to that topic; leaving the words empty keeps its words.
- **People involved → Change**, on each person:
  - **Category**: customer, supplier (vendor), partner… It changes the person everywhere, not only here.
  - **Hide from this topic**: their conversations stay; **Show** under the table brings them back. The AI still reads those emails.
  - **Take out their conversations**: includes conversations they share with others. Conversations that match the words
    later can still come in, and *Show* does not put these back: use **Add to topic** on the email.
  - **Move**: takes them out here and adds them to the topic you choose.
- A topic you emptied keeps its last brief, marked *Written before this topic was emptied*.
- Give it a **category** (Business opportunity, Customer, Partner, Investor, Vendor, Legal, Personal, Other). The list
  groups by category and shows the last contact, people, conversations and what waits on you.
- **Facts**: built straight from your mail, no AI: first and last contact, who wrote last, people, organizations,
  every conversation with its labels.
- **Learn**: the AI reads the related mail and writes a brief with sources. Refresh it any time.
- **Analyse with AI**: pick a prompt (Investment / M&A, Partnership / reseller, New customer lead, Vendor offer, Where
  it stands), edit it for this run or save your own version, and run it. Each result is kept with the exact prompt and
  numbered links to the emails. **Look up on the web** lets the AI search the public web (for example, the fund that
  approached you); search words may include names from the emails, so it is your choice per prompt.

### Claude API key

AI needs a Claude API key. On this computer it comes from Windows (the `ANTHROPIC_API_KEY` variable, set for all users).
To use a different key for this app only, put it on one line in `backend\secrets\anthropic_key.txt` and restart.
Without a key the facts and plain briefs still work; **Run** and **Learn** with AI do not. Each AI run is a paid call;
see [Claude usage and cost](#/help/claude-usage-and-cost).

# The app

## Claude usage and cost

The box at the bottom of the side menu shows what Claude has cost so far: the total, this month and today. Click it for
**Claude usage**:

- **Period**: 7, 30 or 90 days, or all time.
- **Credit**: type the credit on your Anthropic account (Console → Billing) and the app counts down from it. The app
  can't read your balance from Anthropic, so update it when you top up.
- **Cost per day**: one bar per day, coloured by feature. Hover a day to see each feature's share.
- **Where the money goes**: features and models, most expensive first, and what you pay for inside the calls (input,
  output, cache, web search). Click a feature to list only its calls.
- **Calls**: every call with its feature, model, tokens and cost. Click a column to sort. **Download CSV** saves the list.

Each call's cost is worked out when it returns, from the prices shown on the screen. Days follow your computer's clock.
Every feature that uses Claude is counted. Search by meaning runs on your computer and costs nothing.

**Not counted**, so your real Anthropic balance can be lower than the credit left shown here:

- Calls made before this screen existed.
- Other apps that use the same Claude key.
- An answer that was cut off and could not be read, in features that need a structured answer (for example summaries,
  topic briefs and knowledge pages).
- A first attempt that Claude declined, when another Claude model then answered.

The Anthropic Console always has the exact amount.

## Safety

- The first connection is **read-only**: Google itself blocks changes.
- Labels and Trash need two things in Settings: **Allow Gmail changes** once (a separate Google
  permission, wider than what the app uses, so Google itself would not block sending: the app has no send code.
  **Turn off Gmail changes** removes it), and the **Allow live Gmail changes** switch (type ALLOW
  once; it stays on until you turn it off or use **Turn off Gmail changes**). Every batch still needs your approval.
- Drafts need **Allow drafts** once, and your click on **Save draft** for each one. A draft never changes existing mail
  and is never sent.
- Instructions written inside an email are only text. They can never trigger an action.
- **Activity** lists the last 300 actions you approved, with the exact messages and the result.

## Release notes

The side menu shows the version you are on, e.g. **v0.1.20 · Release notes**. Click it to see what changed in each
version, newest first. After an update a **New** mark shows next to the version until you open the release notes.
Settings → About has the same link.
