# Seven-day USD 10,000 sprint

> This is a high-ticket service sprint, not passive income and not a promise.
> USD 10,000 in seven days is very unlikely from zero. It is plausible only if
> you already have a skill, proof, a contactable market and can close deals.

## The arithmetic

From `jobcopilot money lab goal --target 10000 --days 7`:

| Average sale | Margin | Profit/sale | Sales needed | Sales/day |
|---|---:|---:|---:|---:|
| USD 500 | 80% | USD 400 | 25 | 3.57 |
| USD 2,000 | 80% | USD 1,600 | 7 | 1.00 |
| USD 5,000 | 80% | USD 4,000 | 3 | 0.43 |

The USD 500 route needs 25 sales and huge delivery capacity. The USD 5,000
route needs only 3 sales, but requires a credible high-value offer and access
to decision-makers.

## Pick one offer

Choose one, not five:

1. **Small-business IT audit + fix** - USD 2,000-4,000.
   - Audit workstations, backups, accounts, Wi-Fi, antivirus and update policy.
   - Deliver a written report, fix the top 10 issues, and offer a monthly retainer.
2. **Excel / Power BI + Python automation** - USD 2,000-5,000.
   - Clean sales, stock or expense data; build a dashboard; automate the weekly report.
3. **IT support retainer** - USD 1,500-3,000/month.
   - Need 4-7 clients for USD 10,000. Sell 3 months upfront if possible.
4. **Website + booking + email setup** - USD 1,500-3,000.
   - Simple local-business site, booking form, email, backup and handover.

For USD 10,000 this week, the most realistic shape is:

- 2 projects at USD 3,000, or
- 3 projects at USD 2,000 + one USD 4,000 retainer.

## Offer template

> I help [small business type] fix [specific expensive problem].
> For USD [price], I deliver [3 concrete outputs] in [N] days.
> You get a written report, the fixes, and a handover call.
> If I do not find [minimum issue/value], you pay only the USD [diagnostic] fee.
> 50% to start, 50% on delivery.

Do not guarantee a job, ranking, income or "100% security".

## Seven-day schedule

### Day 0 - prepare (2 hours)

- [ ] Choose one offer and one customer type.
- [ ] Write a one-page scope, price, timeline and what is excluded.
- [ ] Prepare two proof examples with dummy/anonymised data.
- [ ] Set up a booking link, payment method and invoice template.
- [ ] Create a lead sheet: name, business, role, email, phone, source, status.
- [ ] Set a hard stop-loss: maximum 20 hours and no spending on ads.

### Day 1 - list 100 leads

- [ ] 100 real businesses with a contact route.
- [ ] 30 personalised emails or messages.
- [ ] 2 useful posts (not spam): a checklist and a before/after.
- [ ] Ask 10 people for referrals.

### Day 2 - 30 more + calls

- [ ] 30 new contacts.
- [ ] 10 follow-ups from Day 1.
- [ ] Book 3-5 calls.
- [ ] Offer a paid diagnostic if they are not ready for the full project.

### Day 3 - close and start

- [ ] Run calls with 5 questions: problem, cost of problem, deadline, decision-maker, budget.
- [ ] Send same-day proposal.
- [ ] Close 1-2 deals.
- [ ] Collect 50% deposit before work.
- [ ] Start delivery immediately.

### Day 4 - deliver + 30 outreach

- [ ] Deliver the first milestone.
- [ ] 30 new contacts.
- [ ] Follow up every proposal after 2 hours and next morning.
- [ ] Ask the first client for a referral.

### Day 5 - second close

- [ ] 30 new contacts.
- [ ] 5 follow-ups.
- [ ] Close another deal or upsell the first client.
- [ ] Invoice milestone work.

### Day 6 - deliver + testimonials

- [ ] Finish or reach a clean milestone.
- [ ] Get a written testimonial.
- [ ] 20 contacts + 10 follow-ups.
- [ ] Review margin: hours, costs, refund risk.

### Day 7 - finish and collect

- [ ] Deliver remaining work.
- [ ] Collect the final payment.
- [ ] Ask every happy client for a referral and retainer.
- [ ] Record everything in the ledger.
- [ ] Decide: repeat, raise price, or stop the offer.

## Outreach script

Short version:

> Hi [name], I work with [business type] on [problem].
> I made a short checklist for [specific issue] - want me to send it?
> If it is useful, I can also audit your setup for [diagnostic price].

Follow-up:

> Quick follow-up: the checklist is attached. The most common issue I see is
> [specific issue]. If you want, I can walk you through it in 10 minutes on
> [day] or [day].

Do not send the same message to hundreds of people. Personalise the first
line and the problem.

## Qualification questions

1. What breaks or costs you the most right now?
2. What happens if it is not fixed for another month?
3. Who approves the purchase?
4. What is the deadline?
5. What budget range is approved?
6. Who is the technical contact?
7. What does "done" look like?

If they will not answer 1-4, it is not a real opportunity yet.

## Payment rules

- 50% deposit before starting; 50% on delivery.
- Written scope and change orders.
- No debit of your own money for client tools or licenses.
- No refund for delivered work unless the contract says so.
- Invoice from a real business identity; keep tax records.
- Do not accept overpayment or "send back the difference" - that is a common scam.

## Daily scoreboard

| Metric | Target |
|---|---:|
| New qualified leads | 30 |
| Follow-ups | 10 |
| Calls booked | 3 |
| Proposals sent | 2 |
| Deals closed | 1-3 total this week |
| Deposits collected | 50% |
| Delivery hours | logged |
| Refunds / disputes | 0 |

## Stop rules

- If 100 contacts produce zero calls, the offer or list is wrong.
- If calls happen but no proposals, fix the offer and price.
- If proposals happen but no closes, fix trust, proof or payment terms.
- If margin after hours is below 30%, raise the price or reduce scope.
- If a client asks for unpaid extra work, pause and issue a change order.
- If anyone asks for a fee, deposit or "training payment", refuse.

## What the apps can and cannot do

- **OMEGA** can research a market, draft the offer, write scripts, make checklists and documents, and help plan the week.
- **Job Copilot** can score job posts, draft applications, build packets, track stages, import ledger entries, evaluate claims, calculate unit economics and track experiments.
- Neither app can log into other websites, create accounts, send email, close a client or move money for you. You still make the calls, send the mail and deliver.

## Using the apps this week

```bash
# Track a bounded experiment
python3 -m jobcopilot money experiment add \
  --name "IT audit sprint" \
  --hypothesis "Small businesses will buy a USD 2,000 IT audit" \
  --end 2026-12-30 --budget 0 --stop-loss 20 \
  --success-metric "2 paid audits"

# Add a real sale
python3 -m jobcopilot money source add --name "IT services" --kind freelance --currency USD
python3 -m jobcopilot money add --source 1 --direction in --type service \
  --amount 2000 --currency USD --note "Half deposit - audit"

# Check the target
python3 -m jobcopilot money lab goal --target 10000 --days 7 \
  --avg-price 2000 --margin-pct 80 --currency USD
python3 -m jobcopilot dashboard
```

Ask OMEGA for the next step each morning:

```text
omega: review my 10k sprint scorecard and choose the single highest-leverage task today
omega: write a follow-up email for this lead without inventing facts
omega: check this client offer for scam signals and unfair terms
```

## Honest conclusion

The Instagram "secret prompt" is not a plan. The fastest legitimate path is a
high-ticket service with proof, outreach, calls, deposits and delivery. If you
have no portfolio or pipeline, treat this week as the start of a 6-month plan,
not a guaranteed USD 10,000.
