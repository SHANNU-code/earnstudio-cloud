# Zero-upfront-cost earnings plan

This is a realistic starting plan, not a promise. I cannot copy a specific
person's earnings scheme from a Facebook profile, and "earn without spending
anything" usually means trading your time and skill instead of money.

## Best fit for your current skills

1. **Local IT support / PC repair** - diagnose, clean, reinstall, back up.
2. **Remote tech support** - setup, troubleshooting, small-business help.
3. **Excel / Power BI dashboards** - stock, sales, expenses, attendance.
4. **Python automation** - rename files, clean CSV, scrape public data (with
   permission), generate reports.
5. **Data cleanup** - deduplicate contacts, fix spreadsheets, summarise sales.
6. **Website setup** - simple portfolio or booking page for local businesses.

These need no inventory and no ad budget. You need a clear offer, proof, and
follow-up.

## What is NOT zero cost

- Dropshipping: product samples, ads, platform apps and refunds cost money.
- Paid courses or "guaranteed earning" groups.
- Any job or visa that asks for a deposit, processing fee or "training fee".
- Crypto/trading bots promising fixed returns.

If someone says you must pay to unlock earnings, stop.

## The two apples

- **Apple 1 - Career:** a stable job (IT support, data, planning).
- **Apple 2 - Cash:** freelance/client income from your existing skills.

The app tracks both. It does not guarantee either.

## Six-month math (honest)

INR 5-10 lakh in six months is INR ~83,000-1,67,000 per month. That is a
**revenue or gross profit** target, not net profit.

Example: if your average service is INR 8,000 and your margin is 80%:

- INR 1 lakh gross profit/month needs ~16 jobs/month.
- INR 1.67 lakh gross profit/month needs ~26 jobs/month.

That is a lot of small jobs. Higher-value services (dashboard + automation +
support retainer) are more realistic than many tiny repairs.

## 30-day start

### Week 1 - proof and offer

- [ ] Pick two offers: "PC repair / IT support" and "Excel/Python cleanup".
- [ ] Write a one-page list of what you can fix, with prices.
- [ ] Prepare 3 before/after examples using dummy data.
- [ ] Create a simple portfolio page (can be a single HTML file).
- [ ] Create a professional email signature and one business phone number.

### Week 2 - free distribution

- [ ] Tell 30 local shops, offices and schools what you do.
- [ ] Post one useful tip (not spam) in relevant local/tech groups.
- [ ] Ask 10 people for referrals.
- [ ] Offer a small paid diagnostic instead of free endless work.

### Week 3 - delivery

- [ ] Deliver 2-3 small jobs.
- [ ] Write down time spent, cost, price and profit per job.
- [ ] Ask for a testimonial and a referral.
- [ ] Fix the process that took the longest.

### Week 4 - raise margin

- [ ] Turn repeated work into a template or script.
- [ ] Offer a monthly support retainer.
- [ ] Drop offers with negative margin or bad clients.
- [ ] Review the ledger and set next month's target.

## Track it in Job Copilot

```bash
# One source per activity
python3 -m jobcopilot money source add --name "Freelance IT services" --kind freelance --currency INR

# Record a real sale (never a fake one)
python3 -m jobcopilot money add --source 1 --direction in --type service --amount 8000 --currency INR --note "Dashboard for shop"

# Record real costs
python3 -m jobcopilot money add --source 1 --direction out --type transport --amount 200 --currency INR --note "Client visit"

# Review
python3 -m jobcopilot money summary --month 2026-12
python3 -m jobcopilot dashboard
```

## Weekly scorecard

| Metric | Target |
|---|---|
| New conversations | 10 |
| Proposals sent | 3 |
| Jobs delivered | 1-3 |
| Profit margin | > 60% |
| Follow-ups | every lead after 2 and 7 days |
| Applications | 3-5 high-fit jobs |
| Interview practice | 2 sessions |

## Red flags

- They ask you to pay a deposit or buy a "starter kit".
- They promise a fixed daily return.
- They ask for Aadhaar/bank/card/OTP before a real contract.
- They want you to sell to friends or recruit more people.
- They push you to work fast on a live store without reviewing unit economics.

Use the Commerce Agent for pricing and the Career Agent for the job side. Every
real payment, message or listing change remains your decision.
