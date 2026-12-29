# Appointments for car repair workshops

> Quiero crear una plataforma SaaS B2B para automatizar la gestión de citas de talleres mecánicos.
>
> *(I want to create a B2B SaaS platform to automate the management of appointments of car repair workshops.)*

![A day with two lifts: an overlapping appointment is refused and explained](pictures/overlap.png)

**What the company decided.** The lift, not the mechanic, limits the agenda, so an appointment reserves hours of a lift and a fifth of the day stays free for
urgent work. A service with a database and a page won over a Node service, a Windows program and an Android app. Eight people made it: six of the staff, plus a
workshop planner and a data protection specialist hired for this project. The Director reopened the plan twice: the business texts promised hours of
mechanics that the sample does not plan, and the first experiment used real appointments without a contract.

**The business in five lines.** First customer: an independent workshop with about two lifts. Alternatives by name, with what each one lacks. Price
19-39 € a month against 5.50-16 € of cost, all marked as assumptions. First channel: a visit with the sample at the counter. Experiment: ten workshops in 14 days
at 29 €, and go on only with three written commitments.

**What it made**

- `citas.py`: the server side. It creates, moves and cancels appointments, refuses overlaps and closed hours, prepares reminders and keeps every
  workshop apart.
- `agenda.html`: the screen of the counter, for a computer and a phone. A cancellation can be undone.

| Moved | Cancelled, and undone if it was a mistake | On a phone |
| --- | --- | --- |
| ![An appointment moved to another hour](pictures/moved.png) | ![A cancelled appointment with a button to undo it](pictures/cancelled.png) | ![The agenda on a phone](pictures/phone.png) |

**How it was judged.** Twelve requests of two workshops, with refused data and a restart in the middle, and twelve steps in a real browser. The first look
found that cancelling failed from the page, and scored it 2 of 5. After one correction all 24 steps passed: function 4, appearance 3, experience 3.
[All the records](evaluation.md)

**What is missing.** There is no real sign-in and no hosting, and reminders are prepared but not sent. Prices, durations and opening hours are assumptions that
nobody has tested. It needs a review of security and data protection before it holds any customer data.

Try it on Linux with Bubblewrap:

```bash
cd product
python3 serve.py citas.py agenda.html --demo
```
