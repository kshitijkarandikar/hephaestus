---
name: friday-admin
description: The weekly admin round. Hours this week, unpaid and overdue invoices, work not invoiced yet, open promises, and a short plan for next week, in one page. Use when the user says "do my Friday admin", "weekly admin", "review my week" or similar. Uses other skills where they fit. Never sends anything.
---

# Friday admin

## Inputs
`context/business.md` (working days, late payment rules, and the owner's own Friday admin list if there is one), `context/invoices-log.csv`, `context/clients.csv`, `context/rates.csv`, the work log, recent files in `outputs/` and `inbox/`, today's date.

## Steps
1. **Use the owner's own list first.** If "My rules" in `context/business.md` describes a Friday or weekly admin routine, follow that list and skip the parts below it does not mention.
2. **Dates.** Today with `date +%F`, and the Monday of this week.
3. **Hours.** `./kit report from=<monday> to=<today>`. List this week's work entries without minutes in one short list, and say once: "If you want these in your hours, tell me roughly how long each took." Do not wait for an answer. If the user gives minutes later, add an entry with `corrects=<id>` for each.
4. **Money.** In `context/invoices-log.csv`, list every unpaid invoice: amount, due date, days overdue (work days out with the computer, not in your head). If `business.md` has late payment rules, say which step each overdue invoice is at. If not, just list them. Totals with `./kit calc`.
5. **Not invoiced yet.** Compare work notes in `inbox/` and work entries in the log with the descriptions and hours in `context/invoices-log.csv`. Name work that has no invoice yet. Never suggest billing the same work twice: when it is unclear whether something is already on an invoice, ask.
6. **Open promises.** From recent summaries and drafts in `outputs/` and notes in `inbox/`: what was promised, to whom, by when. Flag anything that is late, and drafts that are not sent yet.
7. **Next week.** A short plan in the style of the `next-steps` skill, on the owner's working days (from "My rules"; if none are named, Monday to Friday).
8. **Write it down.** Save `outputs/<date>-friday-admin.md` with these parts:
   - **Today:** at most 5 jobs, quickest first.
   - **Decisions for you:** things only the owner can decide (bill this or not, remind this client or not).
   - **Next week:** dated actions.
   - **What I could not check:** for example Google is not connected, or a file was missing.
9. **Drafts as their own files.** If a reminder or an email is needed, ask first, then write each one as its own file (`outputs/<date>-email-<client>.md`) with the `draft-reply` skill. Do not put drafts inside the admin file.

## Rules
- Nothing is sent. No new invoice and no new row in `invoices-log.csv` without the owner's "ok".
- Every sum with `./kit calc`. Every date from the computer.
- Short: the admin file fits on one screen.

## Log
Last step: run `./kit log add task="Friday admin" skill=friday-admin files=<all files you made, comma separated> billable=no outcome=done notes="Nothing sent"`.
