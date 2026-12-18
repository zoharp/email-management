# Orcanos Mail — Help

Orcanos Mail is your daily inbox review, customer memory and to-do list, built on your Gmail.
It **never sends an email and never changes Gmail without your approval**.

**Your first day:**

1. [Sign in](#/help/signing-in) with Google.
2. Let the app [scan your mailbox](#/help/scanning-and-status-lights). After that it updates by itself.
3. Open [Review](#/help/review) every morning: one card per conversation, with a suggested action.
4. Look at [Insights](#/help/insights) for requests nobody answered and people you are waiting on.
5. Teach it how you work in the [Playbook](#/help/playbook).

Pick a page from the menu. Every screen also has a small ⓘ next to its title: point at it (tap on a phone) for a short explanation of the page.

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
  **Scan now** and **Scan earlier mail** open a panel at the top right: what the scan is doing, a progress bar, new and
  failed counts, and when Google slows it down. At the end it says *Scan done* and what changed (or *Scan stopped* and why);
  it closes after 10 seconds or with ✕. The automatic updates show only the small line in the top bar.
- **Your Inbox comes first.** When many conversations changed (for example after you archived or labelled a lot in Gmail),
  the update first reads the ones still in your Inbox for the period you picked on Review (*Today*, *Last 7 days*, …),
  newest first: *Inbox, last 7 days first*. When it says *Your Inbox is up to date · now the other changes*, Review is
  current; the rest keeps going in the background, newest first. Nothing is written to Gmail; it only reads.
- **A stopped update goes on where it stopped.** If the app restarts or an update stops half-way, the next update
  skips the conversations it already read and carries on; it reads one again only if it changed since.
- The app also **updates by itself** every 15 minutes while it is running. If new mail arrives while you work, the
  top bar says *New mail arrived*. Click **Show** when you're ready (your ticked rows stay until then).
- The very first scan reads Sep 1, 2026 to today and takes longer. After a break of more than about a week, the app
  catches up by date.
- *Google asked to slow down* is normal: the scan waits as long as Google asks, then continues.
- **Connect Gmail** appears if the app has no Gmail access (or Google ended it). Click it and allow **read-only**
  access once. The app can read your mail; it cannot change or send anything.

### Status lights

Next to it are two lights (they are only in the top bar, not in the side menu). Click them to open Settings; point at one for details.

- **Gmail**: green = connected (the tooltip says what the app may do: read, write drafts, make approved changes; it never
  sends). Amber = demo mailbox. Red = not connected; use **Connect Gmail**.
- **Claude**: green = the AI is on, so Review summaries, topic briefs, knowledge pages and reply drafts are written by
  Claude. Red = no Claude API key, so plain summaries and templates are used. If Claude itself fails, that screen says so
  and falls back to plain text.

Advanced: `scan.bat` does the same from a command window (`scan.bat 2026-10-01` from a date, `scan.bat year 2026`).

On a computer, the **pearl** on the right edge is the scrollbar: it shows how far down the page you are (percent). A **red
knot** on the string is a P1 (Review, Home, Tasks, Insights): hover to see its name, click to go there.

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
- **Momentum**: is your backlog growing, or are you closing it? An item is an open task or a conversation waiting for your
  answer; a conversation with a task counts once, as the task. Choose 30, 90 or 180 days. **＋ Add chart** adds one of:
  **Backlog** (open items per day, with a 7-day average), **New vs closed** (smoothed), **Trend turning** (red bars = the
  backlog starts to grow, green = you are catching up), **Backlog per week** (start, highest, lowest, end) and **Net closed
  per week**. **×** removes a chart. An email archived in Gmail without a reply counts as closed the day it came.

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
   **Order by**: **Priority** (P1 first, then the newest), **Newest** or **Oldest**. The dates are those on the cards.
   Review remembers your choice on this device too.
   **Topics** (the chips on the right of the Order by line; on a phone, the line below): one chip per topic on the cards, with how many. Click a chip to hide those cards (it fades and is crossed
   out), click again to show them. A card with two topics stays while one of them is shown. **Hide all**, then click the
   ones you want, to see only them; **Show all** brings everything back. Review remembers the hidden topics on this device.
   Conversations already in Trash, Spam or **0. Handled** (also when you moved them in Gmail) are left out. Opening Review checks Gmail for changes first, and cards moved meanwhile drop off by themselves. Only email still in your Gmail Inbox is shown: archive it, Trash it or move it to 0. Handled in Gmail and it leaves Review and Home at the next update (Home checks Gmail on open too). An email deleted forever in Gmail leaves as well.
   **So every card is still in your Inbox:** it has at least one email you received, in the chosen dates, that is in the
   Inbox and not in *0. Handled*, Trash or Spam. *Already Replied* cards are there because you answered but the mail was
   never moved out of the Inbox. Gmail labels each email on its own: a new email in a conversation you moved to Handled
   lands in the Inbox, so the card comes back. Something you moved in Gmail a moment ago may stay until the next update or
   **Scan now**. *N in Inbox* on a card = that many emails of the conversation are still in the Inbox (shown only when
   more than one); Handled moves them all.
   The **action** you pick on a card is saved at once and stays after a refresh, until it runs or a newer email comes (*Draft reply* also ends when you reply).
   Gmail changes only after **Review actions** → **Approve and run**.
   Under the subject: **From** (the sender's name in bold and their address), when, and **how long ago** (*From: **Rami Azulay** <rami@…> · Nov 23, 3:32 PM · 6 days ago*). It is the newest email
   still in the Inbox (not your own reply), in calendar days, Eastern Time: *today*, *yesterday*, *N days ago*. Mail that came in today shows *today* in bold on a yellow
   background, so it stands out (also on Home). Next to it a short **3-month line** shows where the email falls: today is the
   right end, a tick marks the 1st of each month, and the dot is the email, green (this week), yellow (this month), orange
   (up to 2 months) or red. Older than 3 months: a hollow ring on the left end. Hover for the date.
   **To me / Cc:** a tag on every conversation (Review, Home, Insights, Search, Tasks, People, company History) and on each
   email in a conversation says whether you were in **To** (*To me*, blue: written to you), only in **Cc** (grey: for
   your information) or neither (*Group*: a group or list address, or Bcc). A question where you are only in Cc or in a
   group is one priority lower (P1 → P2, P2 → P3; not for a VIP), and with the same priority *To me* comes first.
   Your own priority on a card still wins.
   **Note:** click **📝** (next to the topic **＋**) to write a short note on the email, e.g. *waiting for the PO*.
   It shows on the card in yellow, and on the conversation page under the subject (**📝 Add note** there too).
   **Edit** changes it; empty or **Remove** deletes it. One note per conversation, kept in the app only: it is not
   written to Gmail and not sent to Claude.
2. Each card has a suggested action and the reason. Change it with the action menu if you disagree.
3. Tick the cards you want (or **Select all** to tick every one you see; with a filter on, only those), then
   **Review actions**. The preview lists every message that will change.
4. **Approve and run**. The window closes at once and the actions run in the background, so you can go on working.
   A small message says *Running…*, then *Done*. If something did not run, a window opens on any screen and says what and why;
   nothing is tried again by itself, and a draft you edited is kept. Keep the app open until it says *Done*.
   If a conversation changed in the meantime, it is skipped and suggested again.

### Actions

| Action | What happens in Gmail |
|---|---|
| Draft reply | An unsent draft in the thread. You send it from Gmail. |
| Follow up | A task in the app. No Gmail change. |
| Keep in Inbox | Nothing. Your choice is recorded. |
| Keep latest / handle earlier | Older messages get `0. Handled` and leave the Inbox. The newest stays. |
| Move to 0. Handled | Label `0. Handled`, removed from the Inbox. |
| Trash | Moved to Gmail Trash (recoverable for 30 days). |

**✓ Handled** and **🗑 Trash** on each card move that conversation at once, without ticking and approving: your click is
the approval. *Handled* moves its Inbox emails to `0. Handled`; *Trash* moves the email shown on the card to Gmail Trash.
The card goes away, and the *Done* message has **Undo** (Activity has Undo too). With live Gmail changes switched off the
two buttons are grey.

**Keep latest only** (above the cards) cleans long conversations in one go: in every conversation shown, the newest email
stays in the Inbox and all older ones move to `0. Handled`, whoever wrote them and also from before the chosen dates. You
see the list and approve first. Each card keeps its suggested action; cards set to Handled or Trash are left out.
Gmail may show one row per email; Review shows one card per conversation (*8 in Inbox* on the card).

**Select for Handled** shows when conversations in the list have a task marked Done (and none still open): one click
sets them all to *Move to 0. Handled* and ticks them. Click **Review actions** and approve to move them in Gmail.
Click the line itself (*▸ N conversations with a task marked Done*) to see which ones: subject, sender, date and the
task. The subject opens the conversation, *Task ✓* opens the task; click again to close the list.

**Already Replied** (green label): you answered this email, in Gmail, on your phone or here. Review suggests **Move to
0. Handled**; you still approve it. The open card shows when you replied. A reply counts when it went to the sender or to an
outside person on the email; a forward does not. If they wrote again after your reply, the label goes away. The app sees a reply
at the next scan (every 15 minutes, or **Scan now**). It must be in the same conversation. A sender rule that says Trash still wins.

**💼 Sales? Add** (dashed yellow, next to the topic labels): the conversation may be about selling to a new customer. **Add**
puts it in the **Sales** topic; **✕** means not sales, and it is never asked again. Hover over it to see why (a quote you
sent, a demo they asked for…). Clear cases go to the Sales topic by themselves. See [Topics](#/help/topics).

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
**Unfold all** above the emails. An open email shows a **From** line with the sender's name and address (for your own
emails too, so you see which address you sent from).

**Text / Formatted** above the emails (and above *Show email* on a Review card) chooses how emails look. **Text** is the
saved plain text. **Formatted** reads the email from Gmail and shows it as it was sent: fonts, tables, links, and the
pictures placed inside it. Links open in a new tab; point at one to see where it goes. Your choice is remembered on this
device.

Images from the web (logos, newsletter pictures) stay blocked until you click **Show images** on that email, because loading
them can tell the sender you opened it. Background images are never loaded, and nothing in an email can run. Older quoted
emails are folded under *Earlier emails*. Forwarded emails stay open.
If Gmail is not connected, does not answer, or the email was deleted there, you see the text. A picture that can't be
shown (for example SVG, or over 10 MB in all) is mentioned above the email.

**Attachments** are listed under each email (📎 and the number of files show on a folded email). An open Review card lists
the files of the whole conversation too, newest email first, and its From line shows 📎 and the number of files. Each file has two
buttons: click its **name** to open it online in a new tab, or **⬇** to download it. PDFs and pictures open as they are;
Word, Excel, PowerPoint, CSV, HTML files, an attached email and calendar invites open as a read-only page (text and
tables, no layout, nothing runs and nothing loads from the web). A file that can't be shown (old .doc / .xls, zip, …)
opens a page with **Download**. The file is read from
Gmail when you click it and is not kept by the app, so Gmail must be connected. For email scanned before this, the list is
read from Gmail the first time you open the email.

### Conversation summary

Open a card (or a conversation) and the app shows **where it stands**: the status, what you need to do, who it waits on, a
summary, open items, key facts and a timeline. It also reads the emails quoted or forwarded inside, which you can read
under **Earlier emails inside this one**. The summary is saved. When a new email comes, only that email is added. If
someone forwards a conversation that is already summarised, that summary is reused. Web addresses in the summary are links that
open in a new tab.

Under the summary, **Links** lists every web link in the conversation: its text (or the site), who sent it and when.
Links inside quoted or forwarded emails say *in quoted text*. Links repeated in signatures and footers (the company site,
social pages) are folded under **In signatures and footers**. Links from **your own** signature (your Calendly, your company
site and page) are not listed at all; unsubscribe and tracking links are left out. The links are
found without AI, so they show for every conversation, also short ones with no summary.

Review cards mark dates the same way, in the summary and the one-line description (*18 and 22 December 2026*).

Both summaries (conversation and customer) mark what matters: dates as a yellow date label (the whole date: *Jan 19-20, 2027*, the weekday and the time),
money amounts highlighted as on Review cards (also *€25 /month*, *15K one-time*), and people's names in purple. Amounts
are written in full: *19,000 EUR*, not *19K EUR*. Each open item has a **✕**: click it when the item is done and the line is
struck out (click **↺** to bring it back). The strike-outs are kept in this browser.

To keep Claude costs down, the summary writes itself only for conversations of 3 or more emails. For a shorter one, or for
automatic mail, a newsletter or a meeting invite, click **Summarize with Claude**. A reply that only says *Thanks!* or *OK*
does not rewrite it. Cards headed for Trash or Handled, junk, automatic mail and invites keep the plain one-line summary.

### Mark as task

Open a card and click **Mark as task** to make a task in the app from the conversation. The card then shows **Task ✓**,
also after a refresh, and the link becomes **Open task ✓**: click it to open that task in **Tasks**. Clicking Mark as
task again never makes a second task.

### ＋ Rule: treat mail like this one the same way

Open a card and click **＋ Rule** to make a rule from that email. **From** starts as the sender's address; you can pick
*anyone @ their domain* or *any sender*. **Subject contains** starts with the subject; shorten it to the part that
repeats (for example *Charging Session Ended*). Then pick what to do: a priority, an action to suggest
(Move to 0. Handled, Trash, Keep in Inbox, Draft reply), who it is assigned to, whether to make a task, and a **topic** to add the conversation to. The line
under the form says the rule in words before you save.

The rule is saved in **My assistant**. It runs at once on the last 14 days and after every scan, free (no AI). A Gmail
action is only the card's suggested action: you still approve it with **Approve and run**. Change, switch off or undo
what it did in My assistant.

A rule with a topic adds every matching conversation to that topic, so new mail from that sender joins on its own. A
conversation you took out of the topic stays out. Undo in My assistant takes it out again.

### What it cost

A receipt, order, bill or payment shows what it cost and the card it went on
(💳 $4.99 · …4400; ↩ for a refund; *Bank* for a bank account). The app reads the order total or the amount charged /
due, not line items, savings or credits. Mail a person wrote (a colleague, or a conversation you answered) shows a charge
only when it names a card; a receipt from an automatic address counts even if you forwarded or answered it. Point at the chip to see the words it came from. New mail is read after every scan,
never mail older than 60 days. Amounts in the card's text ($119.27) are highlighted too.
Some senders (Supabase, other Stripe invoices) put the email only in its formatted part; the app reads that part, so
their amount and card are found as well.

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
  The card shows its topics as colored labels on the right, also those you added with *Add to topic* on the conversation; click one to open it.
  Click **＋** next to them to add the conversation to a topic, or start a new one.
  The same labels are on every email list (Home, Insights, Tasks, Search, person and company pages) as soon as a topic is added.
- **Remember for similar emails**: the app saves the kind of work with its sender domain and words
  (the `[TAG]` in the subject is filled in for you). The next matching email shows
  *Looks like GE maintenance · P2 · Nancy, Nikunj* with **Apply**. Edit or turn these off in **Playbook → Kinds of work**.

## Reply drafts

On a Review card, open it and click **Reply**. On a conversation, the **Reply** box is above the emails. What you type is
kept when you close the card or go Back.

1. Choose **Reply** (the sender) or **Reply all** (everyone else on the latest message goes in Cc).
   To change who gets it, click **Change To / Cc**. **To** starts with the sender: click × to remove them, and type to put
   other people there. With To empty you can't send or save; if the sender is left out, the Send box says so. *Write with
   AI* writes to the people in To. **Cc** shows everyone who gets a copy (with Reply all, the people from the email): click × to
   take someone out. In **To** and **Cc** you can type: a name, part of an email, or **@** and a few letters shows
   matching people from People; pick one with ↑↓ and Enter (or click). A full address you type is added with Enter or a
   comma. Click × on a name to remove it. If text can't be added, it stays in the box with *Not added*. With **Reply
   all**, a person you add to To moves out of Cc. Up to 50 people in each box. Check the recipients in the preview.
   Each address shows its company's small logo (when the person or their email domain is in your Companies) and a
   colour: **purple** = Orcanos, **green** = a customer, **yellow** = anyone else.
   **Groups:** with two or more people in a box, **Save as group** saves them under a name. Next time type that name in To
   or Cc and pick the group: its emails are filled in, and you can remove any of them. **Groups** shows your groups, to
   edit, add or delete them. Changing a group does not change a reply you already filled in.
2. Type the reply yourself, or click **Write with AI**. You can first tell it what to say, e.g. *Yes, Tuesday 10am works,
   I'll send the quote by Friday*; if you leave that empty, it answers what they asked. **Undo AI text** brings back what
   was there before.
   **Formatting:** the email goes out formatted (HTML). Select text and click **B** (bold), **I** (italic), **U**
   (underline) or **• List** above the box; in the box it shows as `**bold**`, `*italic*`, `__underline__` and lines
   starting with `- `, and the email shows the real formatting. **Paste** from Word, Gmail or a web page keeps bold,
   italic, underline, lists and links; colours, fonts, tables and pictures are dropped. The Send box shows it formatted.
3. The AI writes the reply in your voice: your **Writing guide**, your Playbook tone, your **How I write** lessons and
   what you taught it. It does not invent prices, dates or promises; anything you must decide shows as a [placeholder].
   Next to *Write with AI*, choose how much it may change your words:
   - **Improve** (the default): you can type your own rough draft as the instruction, and it writes the best email for
     what you want: the point first, blame turned into facts and a clear ask, one next step. Your facts and commitments stay.
   - **Polish only**: it keeps your wording and order and just fixes the English.
   **How it reads what you type:** your words are you talking to them. *Please update the budget file* asks them to
   update it; it never turns into *I'll update it*, even when they asked you to. The reply is in the language you type
   in (English words, English reply, even in a Hebrew conversation), unless their card says which language to use. It
   signs off once. If the AI wants to tell you something (a doubt, why it chose a language), it shows under the box as
   **AI note to you (not in the email)**: that line is never part of the email. Hebrew in the box reads right to left.
   After it writes, type a **comment** under the box (*less accusatory*, *shorter*, *ask for a date*) and click
   **Rewrite**. Your own edits in the box are kept in the rewrite.
4. Edit the text, then **Save as Gmail draft**. You see the recipients and the text once more, then the draft goes into
   Gmail Drafts. **You send it from Gmail.**

**Send from the app.** Off until you allow it once: **Settings → Send email → Allow sending** (Google asks you to
confirm). Then, in the Reply box:

1. Click **Send…**. Nothing goes out yet. A box shows the sender, everyone in To and Cc, the subject and the exact text.
2. Click **Send now** to send exactly that, or **Back** to change it. A sent email can't be taken back.

A reply (Send, Reply all and Gmail drafts) ends with the conversation quoted the way Gmail does it: *On … wrote:* and the
earlier text, so the people you write to keep the context. If Gmail is busy (for example during a long scan) the app says
*Gmail is busy right now… Try again in a minute*; your text stays in the box.

**Forward an email.** Click **Forward** next to an email in a conversation, choose **Forward** in the Reply box, or use the
**Forward** button on an open Review card. It needs **Allow sending**.

1. Choose the email (the newest is preselected), add people in **To** / **Cc**, and a note if you want one.
2. Click **Send…**. A box shows the whole email as it will go out: your note, the original text and its attachments. Read it:
   older emails quoted inside are forwarded too. Untick an attachment to leave it out.
3. Click **Send now**, or **Back**. Your reply text is kept apart.

The text is forwarded as plain text, so colors and layout are not kept; pictures inside the email go as attachments. Up to 18 MB
of attachments. If one can't be read from Gmail, nothing is sent. A forward can't be saved as a Gmail draft. In Insights, a
forward counts as your reply in that conversation.

**Move to Handled** in that box: tick it and, once the email is sent, the Inbox emails of the conversation go to
**0. Handled** in Gmail (on Review the card leaves the list, the page stays where you were, and the *Sent* message shows at the bottom of the screen). Your last choice is kept in this browser
(not ticked the first time). It needs **Allow Gmail changes** and the
ALLOW switch in Settings. If the send fails, or a new email arrived meanwhile, nothing is moved and the app says so.
If the app says the move *did not finish*, the email is already out: don't send it again, move the conversation in Gmail or Review.

Every email needs its own approval, and it is for one conversation only. **Review actions**, My assistant and the AI can't send. The
box warns you when the sender wants replies at another address, or when Gmail also has a draft in the conversation (the
draft stays). If a new email or any other change arrives after the preview, or 15 minutes pass, nothing is sent and you
check again. If Gmail does not answer, the app does not try again: look in **Gmail Sent** first. Sent emails are listed in
**Activity**. **Turn off sending** removes the permission from the app.

On the **Review** list you can do the same in one go: tick *Draft reply* cards, type an instruction on each, then
**Review actions**. The AI writes every draft. **Edit the text right there** before you approve; what you
see is what is saved in Gmail. If you go **Back**, your edits are kept. Once a conversation has a reply
draft, Review suggests **Move to 0. Handled** for it. These drafts use your last **Improve / Polish only** choice
from the Reply box, and the text you approve or send teaches your **Writing guide** (see Playbook → Writing guide).

On a ticked *Draft reply* card you can also pick **Reply** or **Reply all**, and add people with **＋ Add people** (To
or Cc); the AI writes for them. When sending is allowed, tick **Send it** to send instead of saving a
draft (your last choice is kept). Sends are never part of the batch: in the check box each one shows To, Cc and its
text, which you can edit, with its own **Send now**. Each one also has **Move to 0. Handled after sending**: ticked, the
conversation moves to 0. Handled once it is sent; unticked, it stays in the Inbox (your last choice is kept).

**Put an email back:** click **Undo** on the Done message, or in Settings → Activity. If you move it back to the Inbox in
Gmail instead, it shows on Review again after the next update, even though Gmail leaves the 0. Handled label on it.

On your own mailbox, first allow drafts once: **Settings → Drafts in Gmail → Allow drafts**. Google calls this
permission "Manage drafts and send emails", because no Google permission allows drafts alone. The app uses it for
drafts only. **Turn off drafts** removes the permission from the app.

**Cards: what the AI knows about who you write to.** Every person and company has a card with **About** (facts: who
they are, contract, history) and **How to work with them** (your standing instructions, e.g. *Write in Hebrew*, *Call
him Mike*, *Always copy their QA lead*, *Never promise dates*). Edit a card on the person's page, the company's page, or
in the side panel of any conversation (**Cards** for each person on it, **Company card** under Account); it saves when
you leave the box. **Write with AI** follows the cards of everyone the reply goes to, including people you add in
To / Cc, and their company's card.
**Review summaries** and **My assistant** (instructions Claude reads, not plain rules) use the cards too. A card alone
never makes the assistant act: that takes an instruction. A changed card shows in a summary after the next email.

**Teach as you go.** Every message in a conversation has **Teach**. On a message you wrote it is **Teach from what I
wrote**. After you save a draft, **Teach the AI from this reply** appears. Pick **How I write** for lessons about your
writing, e.g. *Never apologise for a delay; give the new date*. Every AI draft uses these lessons. See
[Teach the AI](#/help/teach-the-ai-and-knowledge-pages).

## Tasks and Coming up
**Tasks** lists what you made from Review and Insights (Mark as task, Follow up, Assign to). Nothing in Tasks changes Gmail,
except one box you tick yourself:

**Move to Handled when done:** on a task that has an email (Tasks screen, or the conversation's Tasks panel). Tick it, and
when you mark the task **Done** (on Tasks, the conversation panel or Home), the conversation's Inbox emails move to
*0. Handled* in Gmail. It needs *Allow live Gmail changes* in Settings. It runs in the background: a *Done* message with
**Undo** shows, and a problem opens a window. Nothing left in the Inbox: nothing happens. The task label on Review and
Insights cards does not move mail.

**Last email:** a task on a conversation shows, after the subject, when the conversation's newest email came or went
(*Last email Dec 2 (4 days ago)*; hover for the time). It tells you at a glance how long the thread has been quiet.

**Details:** click a task's title or **Details** to see and change its name, **Assign to**, next step, waiting on and note,
see when and how it was made, and open its email or company. Each field saves when you leave it. Assigning does not
email anyone.

**Topics:** under each task are its topics. A task with an email shows the email's topics (and its customer); click one
to open the topic. Topics sit on the right of the task, as on every list. **＋** (next to the date) adds the task to a topic or starts a new one. On a task with an email this puts the
conversation in the topic, the same as *Add to topic* on the email. A task you typed yourself (no email) keeps the topic on
the task. Topics in the dialog show **Added ✓** with **Remove**. A topic's page lists its **Tasks** (open first); click one
to open it on Tasks.

**Notes:** **+ Add note** on a task saves your own text with it (Ctrl+Enter saves, Esc cancels); **Edit note** changes it.
Also in the conversation's Tasks panel. Empty the text and save to remove it.

**Counts:** each filter on Tasks shows how many tasks it holds, for example *Open 12*, *Overdue 3*, *Done 30*.

**Tasks → Coming up** lists the days that need you: deliveries, meetings, due dates, bills, renewals and trips the app
found in your mail, plus reminders you add yourself. They are grouped by day (Today, Tomorrow, then by date). Each line
shows the date (a window like *Fri, Dec 4 – Tue, Dec 8* for a delivery), the time if there is one, the words around the
date, and a link to the email.

- **Add a reminder:** type what, pick the date (and *until* for a window, a time, a note) → **Add reminder**. On a
  Review card, **Remind me** adds one for that email.
- **Task done = reminder done:** when a task made with *Remind me* is marked **Done**, its reminder moves to the
  **Done** list (off Coming up, Home and the Review card). Open the task again and the reminder comes back.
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
question… — with Gmail's own icon and colour, here and on Review cards and Topics. See *Gmail stars* below. On Overlooked, Waiting and Long cards you can **Comment** (shown on the card and the
conversation), **Remove** (see and **Restore** under *Removed*), **Add to topic**, **Make a task** or **Mute sender**.
None of these changes Gmail.

**Move to Handled** (Overlooked) does change Gmail, after you approve. Click it to see the exact change, then **Approve and
move**: the emails you received that are still in the Inbox, and the newest one even if archived, get *0. Handled* and
leave the Inbox. The card then moves to *Moved to Handled without a written reply*. It needs **Allow Gmail changes** and the
**Allow live Gmail changes** switch in Settings. **Remove** only hides the card in that list; Gmail stays as it is, and a
new email does not bring it back. A card can show *0. Handled* and still be listed: the label is on an earlier email, and
the newest one is not handled yet.

After **Make a task**, the card shows a *Task ✓* tag and **Open task ✓**, kept after a refresh.

### Gmail stars

The star icon shows next to the email on Home, Review, Insights, Tasks, Coming up, Search, Customers, company and person
pages, the conversation, Topics, My assistant, the taught list and Activity. If several emails in a conversation have a
star, you see the one on the newest of them. The icons follow Gmail after each scan.

**Star, change or remove a star, as in Gmail.** Click a star to open the star menu: 11 types (Blue, Orange, Red,
Purple and Green star; Red and Yellow bang; Orange guillemet; Green check; Blue info; Purple question) and **Remove
star**. On the conversation, Review and Insights cards, Search, Topics and Home's important emails, an empty **☆**
shows when there is no star: click it to pick one. Gmail puts the star on the newest email. The icon changes at once;
if Gmail refuses, it goes back and a message says why. Starring changes Gmail, so it needs **Settings → Allow Gmail
changes** and the **ALLOW** switch, like *Move to Handled*. Each change is in **Activity**, with **Undo**.

**Gmail doesn't show the new star?** Reload the Gmail tab: an open Gmail page often shows changes made elsewhere only
after a refresh. Gmail also shows only the star types under **In use** in Gmail **Settings → General → Stars**: drag the
type you picked there.

If Gmail does not take the star type, Gmail shows a plain star and this app still shows the type you picked (Activity
says so). A type you set in Gmail itself always wins.

The star is shown only by its icon next to the subject, not again among the label tags.

The small [1] source links and emails sent from the app (in Activity) have no icon.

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

**Spelling mistakes:** a word that is not in your mail is compared with the words that are. A small slip (*Bedfnot*,
*invocie*, *meeitng*) also searches for the closest word (*Bedfont*, *invoice*, *meeting*), and the line under the
search says *Also searched for …*. Words under 4 letters are left as typed. **Exact** uses the fix only when nothing
matches as typed. Hebrew: *ובדיקה* also finds *בדיקה*.

**Read as a question** (Off / Local / AI, kept for next time): write it like you would say it, e.g. *emails from abrams (customer) that talk about sandbox last month*.
The names, customer, dates and *sent by me* become filters (shown as chips under the box); the rest is searched by words and meaning inside them.
**Local** is free and knows your customers, people and date words; **AI** asks Claude (Haiku) to read only the question, for a small cost. A line under the results shows what the search cost, and today's AI search spend.
More filters: `to:` and `customer:` (a company name or its email domain). Typing `from:`, `to:` or `customer:` in the top box suggests people and companies, as when you write an email.

A word in the subject or the sender's name counts more than the same word deep in the text.

**Order by** (kept for next time):
- **Best match** (default): the emails closest to your words and their meaning first.
- **Newest first**: the same best matches, newest on top. With **Exact**, the newest conversations that have every word.

Search by meaning runs on the server itself; no email text is sent anywhere. The first time, it learns all your mail in
the background (about 18 minutes for ~8,500 emails); after that only new mail, a second or so per scan. Turn it off in
**Settings → Search by meaning** to search by words only.

# Customers and people

## Customers and People

Built from your mail: every organization by email domain, every person by address. Open an organization for its people,
tasks and the full history by year; each conversation there shows who wrote its newest email (*You* when it was you). Mark a person **VIP** and add a note on how to deal with them.

**Prospects** in the side menu opens the same list showing only prospects; the type buttons at the top switch to any other type. When a prospect buys, click **✓ Now a customer** on its page (or change the type in the row's type box); *Since* gets this year if it is empty. **↩ Back to prospect** undoes it. A prospect's page marks *Prospects* in the side menu.

**Deal tab (prospects).** A prospect's page has a **Deal** tab: where the deal stands, what is being sold (modules,
users, licence, services), the terms on the table now, the **terms history** (each offer, ask and change, with its date
and who made it), open points and the next step. Claude reads only the lines about price, licences, term, discount,
payment and contract in all your mail with them, also mail where they are copied. It is written the first time you open
the tab and updated as new mail comes (under the daily Claude limit; past it, click to update). 📌 keeps a line in Key
facts & links. On **Prospects**, *Deal history for N prospects* fills it for all of them, one Claude call each.

### One page or tabs

A company's page shows everything on **one page** (summary and card, emails by year, people, tasks). Click **Tabs** at
the top right to see one part at a time: **Summary** (customer summary, card, website, domains, conversations per year),
**Emails**, **Tasks** and **People**, each with its count. **People** is a table: name, role, email, type, number of
emails and last contact; click a heading to sort, type in the box to find someone, *Mark VIP* on the row. Click **One page** to go back. The app remembers your choice in
this browser.

### Customer tag and customer summary

A conversation about one of your customers shows a green **🏢 tag** with the customer's name, on Review cards and every
list of conversations. Click it to open the customer's page. A conversation counts for a customer when it is with their
company, when one of their addresses is in To or Cc, or when their name is in the subject (for example a partner's
*QBR - Oxford Brain Diagnostics*). Only companies of type **Customer** or **Former customer** get a tag: change a
company's type on its page.

The customer's page starts with a **Customer summary**: where the account stands, what you should do, open items, what
happened lately, key facts and who is who. Claude writes it from their conversations of the last year and, later, reads
only the conversations that changed. The same summary shows under the conversation summary on an open Review card. When
today's Claude limit is reached, it waits for your click on **Summarize the customer with Claude**.

### Key facts and links

Every company page and person page has a **Key facts & links** box (on the right, and on the Summary / Overview tab):
short lines you want at hand, such as the address they log in at, a dashboard, a report, or who to call for support.

- **＋ Add**: type the fact, or paste a link. A pasted link moves to the link box; then write one line on what it is (for
  example *Trace dashboard*). That line is what you click; the site's name shows next to it.
- **📌** next to a line of the **Customer summary** (Key facts) or of **What to know** (Things to know) keeps that line
  here. A link inside the line becomes the link.
- Point at a line for **⧉** (copy the link), **↑** (move up), **✎** (edit) and **✕** (remove, with **Undo**).
- Money, dates and names are marked as in the summaries; standards, regulations and submissions (ISO 13485, 510(k),
  21 CFR Part 11, MDR, CE marking, Stage 1 audit…) are marked in green, here and in every summary.
- Phone numbers and street addresses are marked in purple with a small icon, here and everywhere in the app: click a
  phone to call it; the map icon next to an address opens it in Google Maps.
- **Write the draft** gets these lines with the card, so a reply can give the right address. Nothing here changes Gmail.

### Links in mail

Every company page and person page also has a **Links in mail** box: the web links in their mail, newest first. For a
company: its conversations and any with its address in From / To / Cc. For a person: what they wrote and what you sent
them. **30 days** shows the last month; **All time** shows everything (found without AI, so it costs nothing). Each link
shows who sent it, when, in how many emails, and the conversation (click to open it). **📌** keeps a link in Key facts &
links; **＋ Source** saves it as a [data source](#/help/data-sources) you can add to any email. Signature and footer
links are folded under **In signatures and footers**.

### Company name, logo and website

Customers shows each company's name, logo and website next to its email domain. The app reads them from the company's own
website for every company that has a type. For an unsorted company, open it and click **Get name and logo from the
website**. There you can also type the name or the website yourself; what you type stays.

- The sites are read in the background when you open Customers. A logo is saved and not read again unless you click the
  button or change the website. A site that gave no logo is tried again after a week.
- A **letter** instead of a logo: not read yet, the site refuses automatic reading, or it has no usable icon. Try another
  address of theirs in **Website**, then click the button.
- Only the company's own website is asked. No other service receives your customer list.

### A person's page

Click a person anywhere to open their page. It has tabs:

- **Overview**: how to reach them and what to know. The **Contact** box shows role, company, email addresses, phones,
  website, address and LinkedIn; *signature* next to a value means it came from their own email signature. Open
  **Their signature** to see the newest one as written. **What to know** (outside people only) is written by Claude from
  a year of your mail with them: who they are, what you should do, things to know about them, open items, what happened
  lately and what they write about. It is written the first time you open them, then only conversations that changed are
  read again. When today's Claude limit is reached, it waits for your click on **Summarize with Claude**.
- **Card**: About and How to work with them (used when the AI writes a reply to them).
- **Web profile**: a profile from public web pages, only when you click **Write profile**.
- **Conversations**, **Activity** (emails per month, scorecard) and **Edit** (all fields, email addresses, merge).

The signature is read after every scan for outside people you have written to, from their newest 20 emails. A role or
phone you type in Edit stays; clear it and the signature fills it again. Colleagues and senders you never wrote to (shops,
newsletters) are skipped.

### Change anything about a person

Right on the **People** list: set each person's **Status** (*Active* or *Not active*, e.g. someone who left their company;
not-active rows show faded) and click **+ Add note** under their name to write a note (it is the *About* text on their
card, so Write the draft uses it too). The **Status** box at the top shows only active or only not-active people. A customer's or
prospect's page has the same Status box and **+ Add note** on its **People** tab.

Open them and click **Edit**. You can edit their name, company (pick one or type a new one), role, relationship (e.g. *decision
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

- **Sender rules**: for an email address, domain, subject words or **text words**, choose *junk*, *keep*,
  *important*, *handled* or *trash*. Your rules beat the built-in guesses.
- **Pages**: tone and style, how to treat emails, spam and noise, important people. Edit freely; every save keeps the
  old version.
- **Kinds of work**: what you saved with *Remember for similar emails* (see
  [Priority and kinds of work](#/help/priority-and-kinds-of-work)).
- **VIP rules**: see [VIP rules](#/help/vip-rules).
- **How I reply**: see [How I reply](#/help/how-i-reply).
- **Taught the AI**: everything you taught, see [Teach the AI](#/help/teach-the-ai-and-knowledge-pages).
- **Text marks**: what summaries, key facts and briefs highlight (links, versions and custom field codes such as
  *CS444* in grey, phones, addresses, money, dates, standards, names), each with an example. Built in, not editable yet.
- **Export** to Markdown files, **Import** sender rules (preview first).

### How sender rules apply

A new or changed rule (or VIP mark) also re-applies to the mail already saved. No new scan is needed. To run it again
yourself, use **Apply rules to saved mail**. Mail that a rule turns from junk back into kept is read again from Gmail
(read-only), because its text was not saved.

Review always uses your current rules, even before the re-check ends: a *keep* rule means that sender's mail is never
suggested for Trash. A *trash* rule also keeps that sender out of Insights, People and search.

### Rules on words in the email text

**Text contains** matches words anywhere in the subject or the email text. Add **Only from** (an address or a domain)
to limit it to one sender. Example: your SMS messages reach you by email, all from one address, so a rule on that sender
would trash the real ones too. Most SMS adverts end with an opt-out line (*להסרה השב הסר*), so this rule catches only
the adverts:

*Text contains* `להסרה` · *Only from* `smsbymail.com` → **Trash**

Which rule wins: text + sender, then email address, then domain, then subject, then text from anyone. A *trash* rule
only suggests Trash on Review. Nothing moves in Gmail until you approve. In the Domain box you can paste a link or an
address (`https://x.com/…`, `name@x.com`): the app keeps only the domain.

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

## Writing guide

Playbook → **Writing guide** holds your standing instructions for every AI draft: voice, format, what to avoid, how to
handle each situation. Click **Edit** to change it; every version is kept.

**It learns from you, with your approval.** Each comment you give a draft, and each draft you edit before you send it
or save it to Gmail drafts, is kept. **Suggest changes** sends the new ones, with the guide, to Claude (one call, counted
in Claude usage). With 5 new ones it also runs by itself, under your daily limit. Claude suggests a few small changes:

- **Add** a line (it goes under *Learned from your comments* at the end),
- **Change** a line (old text struck out, new text below),
- **Remove** a line.

Each shows why. **Accept** changes the guide, **Edit** lets you reword it first, **Reject** drops it. Nothing changes the
guide until you accept. *What you told the drafts lately* lists your recent comments and edits. Email text is not sent
to Claude here: only your instructions, the drafts, your comments and the text you sent. It never changes Gmail.

## How I reply

Playbook → **How I reply** shows what the app learned from the mail you sent:

- how much of the mail to you you answer, and how fast,
- how long your replies are, your usual greeting and sign-off,
- by audience (customers, colleagues…) and by person,
- *why* you answer (for example: mail with a question vs without, To you vs Cc).

**Learn my style** sends a sample of your replies (up to 60, each with the email it answers) to Claude. It saves your
style as *How I write* lessons: one overall and one per audience. AI drafts then write like you, in the style for the
person you are answering. Edit or delete the lessons under **Taught the AI**. It never changes Gmail.

## Data sources

**Data sources** (side menu → Learning) is your library of web links to send again: a user guide, a customer portal, a
price list, a video, a form. Each one has a **name** and your **description** (what it is and when to send it).

**Save a link**
- Next to every link found in mail (the **Links** section of a conversation summary, and **Links in mail** on a company
  or person page) there is **＋ Source**. Click it, give the link a name (the link text is filled in) and a description,
  and **Save**. **✓ Source** means the link is kept already: click it to change its name or description.
- Or click **＋ Add** on the Data sources screen and paste the link yourself.
- The app keeps the line of the email the link came from and the conversation, so you can see where it was found.

**The AI description.** Right after you save, Claude writes a short search description and a few search words (✨), from
the name, your description and that email line, so you find the link later with words you did not type yourself. It
never opens the link (a link in mail can be a one-time login). It is a tiny Haiku call and runs only under your daily
limit; **✨ Describe** asks again. Without a Claude key, search uses your own words only.

**Add a data source to an email.** In the **Reply** box (or the note of a **Forward**), click the **🔗 Data source** tag.
A search opens: type a few words (name, description, search words, part of the address) and click **Add**. The link goes
into your text as *Name: link*, where your cursor was (or in the empty lines of a new reply). With nothing typed, the
links already in this conversation, or used in it before, come first, then the most used. Nothing is sent: you still see
the whole email before **Send now**.

**On the Data sources screen**: search, **Edit** (name, link, description), **✨ Describe**, 🗑 remove (the link stays
in your mail), and **Where it was used** for the emails you added it to.

## Topics

A topic gathers the conversations about one thing (a deal, a customer issue, a visa case).

- **Create** one from words, or from a conversation with **Add to topic**. Words in "quotes" must appear as a phrase;
  common words like *re* or *fwd* are ignored. **Rename** the topic (next to its name; Enter saves, Esc cancels) or **Change words** any time.
  *M&A* and *M A* are two topics; a name already used is refused. Old names are not kept; **Take out** a conversation that does not belong.
  A topic with no words connects nothing until you add words or conversations. **Remove word matches** drops the
  words but keeps the conversations you added by hand; **Delete topic** is at the top of the topic page.
- **Conversations tab:** each row has a **✓ Handled** button, yellow while the conversation is in your Inbox (it moves it to 0. Handled after the preview and Approve), grey once it is handled. **📝 Add note** on a row is the same note as on Review.
- **On a conversation**, the **Topics** card in the side panel lists the topics you added it to: open one, **Take out**, or
  **Add to topic**. You stay on the email and can add it to several topics; a topic it is already in shows *Added ✓* and
  **Remove**, which takes it out (the topic's words don't bring it back). **Done** closes the list. A topic that gathers
  the email only by its words is not listed there. **New topic** with a name that exists adds to that topic and keeps its
  words and category. With a Claude key, creating a new topic writes its brief (a paid call).
- **Create topic** on an email closes at once and works in the background; keep working. If it fails, a message stays at
  the bottom of the screen: click it to get the dialog back as you filled it. If only the AI brief fails, the topic is
  saved; click the message to open it, then **Learn again**.
- A new topic with a name that exists adds to that topic; leaving the words empty keeps its words.
- **Sales** fills itself. After every scan the app links conversations about selling to a new customer: the company is a
  prospect or lead, you sent pricing, a quote or a proposal, you offered a demo or a trial, or they asked for one. When it
  is less sure, the Review card shows **💼 Sales? Add**: click it to add the conversation, or **✕** if it is not sales (it
  is never suggested again). Hover over it to see why. Quotes and renewals for customers you already have are only
  suggested. Suppliers, newsletters and colleagues are never sales. **Take out** on the Sales topic is final too. No AI is used.
- **People involved → Change**, on each person:
  - **Category**: customer, supplier (vendor), partner… It changes the person everywhere, not only here.
  - **Hide from this topic**: their conversations stay; **Show** under the table brings them back. The AI still reads those emails.
  - **Take out their conversations**: includes conversations they share with others. Conversations that match the words
    later can still come in, and *Show* does not put these back: use **Add to topic** on the email.
  - **Move**: takes them out here and adds them to the topic you choose.
- A topic you emptied keeps its last brief, marked *Written before this topic was emptied*.
- Give it a **category** (Business opportunity, Customer, Partner, Investor, Vendor, Legal, Personal, Other), or your own:
  **+ New category…** at the end of any topic category list. Your own category stays on the lists as long as a topic uses it. The list
  groups by category and shows the last contact, people, conversations and what waits on you.
- **Facts**: built straight from your mail, no AI: first and last contact, who wrote last, people, organizations,
  every conversation with its labels.
- **The topic page** has tabs, like a company page: **Summary**, **Conversations**, **People**, **Tasks**, **AI wizard** and
  **Full brief**. The **Conversations** tab counts conversations; its list says how many emails they hold
  (a topic card's *29 emails* can be 3 conversations).
- **Ask the AI** (Summary tab): write what you want arranged for this topic, one question per line. For a car lease, for
  example: *When does the lease end? Who do I call to return it? Can I extend or change the car? What does it cost?*
  Click **Learn again**: the summary answers each question from the emails, with the email number [n] it comes from, or
  says *Not in the emails*.
- **Summary**: *For you* (what to do next), your questions, **Key dates**, **Money**, open items (✕ strikes one out),
  people with their phone or email when the emails give it, next steps. Dates, amounts and names are marked. 📌 next to
  a line keeps it in **Key facts & links**.
- **Fields**: in Ask the AI, a short line with no question mark (*Car type*, *Lease start*, *Lease end*, *Monthly
  payment*) is a field. After **Learn again** the fields show as a table at the top of the summary, with just the value
  (or *Not in the emails*).
- **From an AI wizard result**: **📌 Pick key facts** has Claude suggest short lines (dates, money, who to call, options;
  a short paid call). Untick or edit lines, then **Keep**: they go to Key facts & links. 📌 next to any line or table row
  of a result keeps just that line (no AI). **Use these questions in the Summary** adds the prompt's headings to Ask the AI.
- **Key facts & links**: short lines you keep for the topic (the dealer's phone, the return portal). ＋ Add, ✎, ↑, ✕.
- **Tasks**: tasks on the topic's emails and tasks you add with **＋ Add task** (a task with no email, kept on the topic).
- **Learn**: the AI reads the related mail and writes a brief with sources. Refresh it any time. The whole brief is on
  the **Full brief** tab, where you can edit it.
- **Analyse with AI**: pick a prompt (Investment / M&A, Partnership / reseller, New customer lead, Vendor offer, Where
  it stands, Contract / lease / renewal), edit it for this run or save your own version, and run it. To write your own,
  pick **＋ New prompt (write your own)…** at the end of the list, write what you want, and click **Save as a new prompt**:
  it is then on the list for every topic. Each result is kept with the exact prompt and
  numbered links to the emails. **Look up on the web** lets the AI search the public web (for example, the fund that
  approached you); search words may include names from the emails, so it is your choice per prompt.

### Claude API key

AI needs a Claude API key. On this computer it comes from Windows (the `ANTHROPIC_API_KEY` variable, set for all users).
To use a different key for this app only, put it on one line in `backend\secrets\anthropic_key.txt` and restart.
Without a key the facts and plain briefs still work; **Run** and **Learn** with AI do not. Each AI run is a paid call;
see [Claude usage and cost](#/help/claude-usage-and-cost).

# The app

## The side menu

- Your **signed-in email** shows under the logo, so you always see which mailbox you are in (also in the phone menu).
- Click a **section name** (*Mail*, *Relationships*, …) to fold it; click again to open it. The ▾ shows the state. A folded section still shows
  the page you are on. The folded sections are remembered on this device.
- The menu scrolls by itself; the **bottom box stays in place**: what Claude has cost, how many conversations are kept, the time zone,
  whether sending is on, and the version (*Release notes*). The top bar stays at the top when you scroll.
- Gmail and Claude status are the two lights in the top bar (see *Status lights*), not in the side menu.

## Claude usage and cost

The box at the bottom of the side menu shows what Claude has cost so far: the total, this month and today. Click it for
**Claude usage**:

- **Period**: today, 7, 30 or 90 days, or all time.
- **Daily limit**: when today's Claude cost reaches it (default $1), the app stops calling Claude by itself (card
  summaries, conversation summaries on open, My assistant) until tomorrow. What you click still runs. **Change** sets it;
  $0 means only what you click. The **Claude cost** tile in the side menu says *Daily limit reached* when it is.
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

### Claude models

**Settings → Claude models** chooses the model for each feature. Each model has a short note on what it is good at and
what it costs, and each feature says what it does, how often it runs and which model fits it:

- **Opus**: writes best, costs the most. Recommended for **Topic briefs** (rare, long, quality matters most).
- **Sonnet**: very good for most work at half the price of Opus. Recommended for the **Conversation brief**, My
  assistant, Suggested company types, Reply drafts and the Customer summary.
- **Haiku**: fast and about 1/20 of Sonnet's price, for short, simple jobs. Recommended for **Review card summaries**
  (a topic and one line, for many cards a day).

The recommended model is marked in each menu. Pick another one any time; the note then says what is recommended.
**All back to Opus** switches everything to Opus; **Defaults** puts every feature back on its recommended model. A change
applies to the next call; nothing already written is redone. To cap what you pay per day, see **Daily limit** on
Claude usage.

## Safety

- The first connection is **read-only**: Google itself blocks changes.
- Labels and Trash need two things in Settings: **Allow Gmail changes** once (a separate Google
  permission, wider than what the app uses, so Google itself would not block sending: the app never sends with it.
  **Turn off Gmail changes** removes it), and the **Allow live Gmail changes** switch (type ALLOW
  once; it stays on until you turn it off or use **Turn off Gmail changes**). Every batch still needs your approval.
- Drafts need **Allow drafts** once, and your click on **Save draft** for each one. A draft never changes existing mail
  and is never sent by itself.
- Sending needs **Allow sending** once (its own Google permission, which can only send), and your click on **Send now**
  for each email, after you see the text and everyone who gets it. One approval sends one email, once.
- **Formatted** emails are read from Gmail with the read-only connection and not saved. Scripts and forms are removed, and
  images from the web load only after **Show images**.
- Instructions written inside an email are only text. They can never trigger an action.
- **Activity** lists the last 300 actions you approved, with the exact messages and the result.
- **✓ Handled** / **🗑 Trash** on a Review card run at once (the click is the approval), through the same checks, and
  only with live Gmail changes switched on.
- **Undo**: the *Done* message after *Approve and run* (or a quick button) has **Undo** for the whole batch, and each row in Activity has its
  own. It puts back only what that action changed: back in the Inbox, out of Trash (within Gmail's 30 days), the draft
  deleted (if you did not send it yet), the Follow up task canceled. Anything you changed since in Gmail stays. Undo needs
  the same permission as the action. An email you **sent** cannot be undone.

## Release notes

The side menu shows the version you are on, e.g. **v0.1.20 · Release notes**. Click it to see what changed in each
version, newest first. After an update a **New** mark shows next to the version until you open the release notes.
Settings → About has the same link.
