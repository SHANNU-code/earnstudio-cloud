'use strict';

/* Copy-ready prompts. Replace anything inside [square brackets]. */

const PROMPTS = [
  {
    id: 'p01', category: 'Outreach', title: 'WhatsApp / DM Outreach to a Local Business',
    desc: 'Send this to a shop, café, gym, coaching centre or boutique. Keep it short and personal.',
    text: `You are helping me write a short, friendly WhatsApp message to a local business owner.

My name: [Your name]
Business I am messaging: [Shop/business name] — they sell [what they sell]
What I offer: [e.g., 10 custom social media posts per month / a simple one-page website / an Excel stock sheet]
One specific thing I noticed about them: [e.g., their Instagram has no festival posts since last month]
My price: [₹ amount] (first-client offer, optional)
My sample work link: [Google Drive / portfolio link, if any]

Write a message under 80 words that:
1. Mentions the specific thing I noticed (not generic praise).
2. Says who I am and what I can do for them in one line.
3. Offers to send 2 free sample posts/designs made for their business — no obligation.
4. Ends with one simple question ("Should I send the samples here?").
Friendly, respectful, no hype, no emojis overload (max 2). Give me 2 versions: one shorter and one slightly more detailed.`,
  },
  {
    id: 'p02', category: 'Outreach', title: 'Cold Email to a Small Business',
    desc: 'For email enquiries or contact forms. Works for shops, clinics, real estate, coaching centres.',
    text: `Write a short cold email (under 120 words) to [business name], a [type of business] in [city].

About me: [Your name], freelance [service].
Why I am writing: I noticed [specific observation — e.g., your website takes 6 seconds to load / your menu is only a blurry photo on WhatsApp / your Google listing has no photos].
What I can do: [one clear outcome, e.g., design a clean one-page menu website with a WhatsApp order button].
Offer: [price] and delivery in [days].
Call to action: "Would a 10-minute call this week be useful?" or "Can I send 2 free sample designs?"

Subject line: give me 3 short options.
Tone: polite, direct, confident, no buzzwords and no false claims. Include one sentence that shows I understand their customers.`,
  },
  {
    id: 'p03', category: 'Sales', title: 'Fiverr / Upwork Gig Description',
    desc: 'Use when creating a gig or a service listing so buyers understand exactly what they get.',
    text: `Write a high-converting Fiverr/Upwork gig description for my service.

Service: [e.g., I will write a professional resume and cover letter]
Buyer: [e.g., freshers and job-switchers in India]
What is included: [list exactly what they get, e.g., 1 resume + 1 cover letter + LinkedIn headline, PDF + editable file]
Delivery time: [e.g., 2 days]
Revisions: [e.g., 2 free revisions]
My experience: [honest statement — e.g., I have written 5 resumes for friends; do not exaggerate]
Price: [₹ / $ amount]

Structure:
1. A strong first line with the main benefit (under 12 words).
2. "What you will get" as 5 bullet points.
3. "Why choose me" as 3 short honest points.
4. "Please message me before ordering if..." (2 points to set expectations).
5. A friendly closing line asking them to order or message.
Keep it around 200–250 words. Include 5 search keywords and 5 FAQ questions with short answers.`,
  },
  {
    id: 'p04', category: 'Sales', title: 'Freelance Proposal Reply (Upwork / Fiverr Enquiry)',
    desc: 'Use when a client posts a job or messages you. Personalised proposals win far more than copy-paste ones.',
    text: `I need a proposal reply to a freelance client.

The client's post/message: [paste it here]
What they need (in my words): [summarise their problem in 1–2 lines]
My relevant skill/experience: [2–3 honest points]
How I would do it: [your approach in 3 steps]
Deliverable and timeline: [what you will deliver, by when]
Price: [amount] — [how many revisions / what is not included]

Write a reply under 150 words:
1. First line shows I read their post (mention their actual requirements).
2. Two lines on how I will solve it.
3. One line on my honesty/availability.
4. End with one question that moves things forward (e.g., "Do you have any reference examples?").
No flattery, no "I am the best", no generic template language. Give 1 version plus a shorter version for chat.`,
  },
  {
    id: 'p05', category: 'Sales', title: 'Scope Questions to Prevent Extra Free Work',
    desc: 'Ask these before starting a project so you do not end up doing unlimited revisions for free.',
    text: `I am about to start a freelance project for a client. Help me write a short message that confirms the scope politely.

Project: [e.g., logo design for a café]
My price: [₹ amount]
What I think is included: [e.g., 2 initial concepts, 1 chosen logo, 2 rounds of revisions, PNG + JPG + SVG files]
Timeline: [e.g., 4 days after receiving content]
Payment terms: [e.g., 50% advance, 50% before final files]

Write a friendly WhatsApp/email message that:
1. Mentions the price, deliverables and timeline in simple numbered lines.
2. Lists 3 questions I still need answered (e.g., exact spelling of business name, preferred colours, content they will send).
3. Says clearly: additional concepts or revisions beyond the included rounds will cost [extra amount].
4. Asks them to reply "OK" to confirm and share the 50% advance.
Keep it under 130 words, professional and warm — not legalistic.`,
  },
  {
    id: 'p06', category: 'Delivery', title: 'Resume Rewrite (Client Work)',
    desc: 'Turn a rough resume into a strong one. Always verify facts with the client before delivery.',
    text: `You are an expert resume writer for Indian job seekers. Rewrite the resume below for the target role.

Target job/role: [job title and company, or paste the job description]
Candidate background: [paste their old resume or notes]

Rules:
- Keep every fact true. Do not invent numbers, companies or degrees. If a number is missing, write [add number].
- Use a clean single-column structure: Summary, Skills, Experience/Internships, Projects, Education, Certifications, Achievements.
- Start each bullet with a strong action verb and include a measurable result where possible.
- Tailor keywords to the job description (for ATS), but keep the language natural and simple.
- Freshers: highlight projects, internships, volunteer work and skills instead of inventing experience.
- Output length: one page (about 350–450 words).

Then add:
1. 3 questions for the candidate to fill the missing details.
2. A matching 4-line cover-letter paragraph.
3. A one-line LinkedIn headline and a 2-line LinkedIn About section.`,
  },
  {
    id: 'p07', category: 'Delivery', title: 'Cover Letter for a Client',
    desc: 'Short, specific cover letter tailored to one job. Never generic.',
    text: `Write a concise cover letter (under 250 words) for this job.

Job description: [paste]
My details: [name, education, skills, 1–2 projects or achievements, why I want this job]

Rules:
- Start with a strong, relevant sentence — no "I am writing to apply for".
- Paragraph 2: connect two of my actual skills/projects to the company's needs in the job description.
- Paragraph 3: show I know something real about the company/role and explain why I fit.
- End with a confident, polite closing.
- Do not repeat the resume line by line. Do not invent experience. Keep language simple and human.
- If I have not given enough information, ask me 3 quick questions before writing.`,
  },
  {
    id: 'p08', category: 'Delivery', title: 'Blog Post Outline + Draft',
    desc: 'A full first draft that you then fact-check and rewrite in your own voice.',
    text: `Act as a content writer. Create a blog post for this client.

Topic: [title or topic]
Target reader: [e.g., small shop owners in Andhra Pradesh]
Primary keyword: [keyword]
Secondary keywords: [2–4 keywords]
Word count: [e.g., 1000 words]
Tone: [friendly, simple English / formal]
Call to action: [e.g., contact us on WhatsApp for a free demo]
Facts or points that must be included: [paste client notes]

Deliver:
1. 3 headline options.
2. A meta title (under 60 characters) and meta description (under 155 characters).
3. A detailed outline with H2/H3 headings and 2–3 bullet notes per section.
4. The full article draft using short paragraphs (max 3 lines), practical examples for an Indian reader, and a simple FAQ section with 4 questions.
5. Mark any statistic or claim that needs verification with [VERIFY].

Avoid keyword stuffing, filler intros and claims that sound like ads. Write like a helpful human.`,
  },
  {
    id: 'p09', category: 'Delivery', title: 'Social Media Post Pack (Captions + Ideas)',
    desc: 'For local businesses. Pair with Canva designs to make a 10–15 post monthly pack.',
    text: `Create a one-month social media content pack for a local business in India.

Business name: [name]
Type: [e.g., café / boutique / gym / coaching centre]
City: [city]
Target customers: [describe]
Offers or events this month: [festivals, sales, new arrivals, admission season]
Tone: [friendly, energetic, traditional]
Contact number/Instagram to include: [handle]

Give me:
1. A content calendar for [10 or 15] posts. For each post: Day, post type (offer / festival / educational / behind-the-scenes / customer review / festival greeting), and the design idea in one line.
2. For each post: a caption in [English / Telugu / Hindi / mix] under 60 words, ending with one clear call to action and the contact number.
3. 5 relevant hashtags per post (local + niche).
4. 3 short WhatsApp status lines they can reuse.
Keep the language natural for local customers. Do not invent fake discounts or fake customer names.`,
  },
  {
    id: 'p10', category: 'Delivery', title: 'Logo Design Brief & 3 Concepts',
    desc: 'Use AI to explore directions fast, then build the final vector yourself.',
    text: `Help me design a logo for a client. I will handle the final vector work; I need a clear brief and concept directions.

Business: [name] — [what it does] in [city]
Customer type: [e.g., students, families, workers]
3 words the owner wants us to feel: [e.g., trustworthy, modern, fast]
Colours they like/dislike: [e.g., likes green and cream; dislikes bright red]
Style preference: [minimal wordmark / icon + text / emblem / vintage]
Must include: [exact spelling of name, tagline if any]
Where it will be used: [board, packaging, WhatsApp DP, visiting card]

Output:
1. A polished logo brief (business, audience, personality, style, colours).
2. 3 clearly different concept directions. For each: concept name, icon idea, font style, colour palette with hex codes, and why it fits.
3. Detailed text prompts I can use for an AI image tool to generate a clean flat vector-style mark on a white background for each concept (no real brand names, no gradients, simple shapes).
4. A final checklist: is it readable at 32px, works in one colour, and NOT similar to a well-known brand?`,
  },
  {
    id: 'p11', category: 'Delivery', title: 'Presentation Outline + Speaker Notes',
    desc: 'For college seminars, business pitches and training decks.',
    text: `Create a presentation outline for [audience].

Topic: [topic]
Purpose: [e.g., college seminar / sales pitch / class project]
Number of slides: [10–15]
Duration: [minutes]
Tone: [simple academic / professional / conversational]
Must include: [key points, data or examples]

For each slide give:
- Slide title (max 6 words)
- 3–5 short bullet points (max 8 words each — slides should not be paragraphs)
- A visual suggestion (chart, icon, diagram or photo idea)
- Speaker notes: 40–70 words the presenter can say naturally

Also include:
- A 3-slide opening that hooks the audience.
- One slide with a simple comparison table or diagram described in text.
- A closing slide with 3 key takeaways and 2 likely audience questions with answers.
Mark any facts I should verify with [VERIFY].`,
  },
  {
    id: 'p12', category: 'Delivery', title: 'Short Video Script (Reel / YouTube Short)',
    desc: 'Use for content creators and local businesses. Ask for hook options and a shot list.',
    text: `Write a 30–45 second short video script (reel/YouTube Short) for [creator/business].

Topic: [what the video is about]
Audience: [e.g., college students / gym beginners]
Goal: [follows / enquiries / sales / awareness]
Language: [Telugu / Hindi / English / mix]
Products or details to mention: [prices, offers, contact]

Output:
1. 5 hook lines for the first 2 seconds (curiosity or relatable problem, no clickbait lies).
2. The full script in two columns: ON-SCREEN TEXT/CAPTION | VOICEOVER WORDS. Keep it under 110 spoken words.
3. A shot list: 5–7 simple phone shots with what to show in each.
4. An ending call to action and a short caption with 5 hashtags.
5. A suggested on-screen title (max 5 words).
Make it sound like a real person talking, not an advertisement.`,
  },
  {
    id: 'p13', category: 'Delivery', title: 'Spreadsheet Formula / Cleanup Help',
    desc: 'For data entry and Excel/Sheets gigs. Describe your data clearly.',
    text: `I am working on a spreadsheet task for a client. Help me solve it step by step.

What I have: [describe the sheet: columns, sample rows, number of rows]
What I need: [e.g., remove duplicate phone numbers, split full name into first/last, total sales per month, flag overdue payments]
Tool: [Google Sheets / Excel / Excel for Mac]
My skill level: [beginner / intermediate]

Please give me:
1. The exact formula(s) or method, written for my tool, with a plain-English explanation.
2. If a formula might differ between Google Sheets and Excel, show both.
3. A small sample table showing the before and after result with 3 invented rows.
4. Step-by-step click instructions for a beginner.
5. Common mistakes to check and how to verify the result.
If a Python/pandas script would be faster for more than 5,000 rows, include a simple script with comments.`,
  },
  {
    id: 'p14', category: 'Delivery', title: 'Translation with Human Quality Check',
    desc: 'Never deliver raw AI translation — use this prompt and review it yourself.',
    text: `Translate the following text from [source language] to [target language].

Audience: [e.g., customers in Andhra Pradesh]
Purpose: [e.g., website page / advertisement / subtitle file / notice]
Tone: [formal / friendly / religious / technical]
Do not translate: [names, brand names, technical terms to keep in English]

Text to translate:
[paste text]

Rules:
1. Translate meaning naturally — not word for word. Use everyday words the audience actually uses.
2. Keep all numbers, dates, names and prices exactly correct.
3. For subtitles, keep each line under 42 characters and preserve the original timing.
4. If a sentence is ambiguous or has a cultural nuance, translate your best version and add a note [NOTE: ...] below it.
5. After the translation, list 5 terms you were unsure about for me to double-check with the client.`,
  },
  {
    id: 'p15', category: 'Delivery', title: 'Study Notes & Practice Questions (Verify Answers!)',
    desc: 'Use for tutoring prep or creating notes to sell. Always solve every question yourself.',
    text: `Create study material for [class/level] students on the topic: [topic].

Syllabus/exam: [e.g., AP board Class 9 Maths / MCA entrance computer fundamentals]
Language: [English / Telugu medium]
Number of pages: [3–5]

Include:
1. A one-paragraph simple explanation of the concept with a real-life example.
2. Key formulas/definitions in a table.
3. 3 solved examples, step by step.
4. 10 practice questions: 5 easy, 3 medium, 2 exam-style.
5. An answer key with short explanations for every question.
6. 3 common mistakes students make and how to avoid them.

Rules: keep the math and facts 100% accurate; double-check every calculation. If you are not certain about a step, mark it [CHECK] rather than guessing.`,
  },
  {
    id: 'p16', category: 'Delivery', title: 'Simple One-Page Website (Ask AI to Code It)',
    desc: 'Build a clean mobile-friendly page you can host free on Netlify/GitHub Pages.',
    text: `Write a complete, single-file HTML page (HTML + CSS + tiny JS, no external libraries) for a local business.

Business: [name] — [what they sell] in [city]
Pages/sections needed on one page: Home/hero, About, Products or Services (5 items with [price]), Photo gallery placeholders, Customer reviews (3), Location + timings, Contact.
Contact: WhatsApp number [number], phone [number], Instagram [handle] — the WhatsApp button should open wa.me with a pre-filled message asking about [product].
Design: clean and modern, colours [e.g., dark green and cream], readable on mobile, no stock photos (use tasteful colour blocks / emoji icons).
Also include: page title, meta description, and a simple working enquiry form that opens WhatsApp with the typed message (no backend).

Give me the full code in one block, then short step-by-step instructions to publish it free on Netlify Drop.`,
  },
  {
    id: 'p17', category: 'Money', title: 'Invoice Email / WhatsApp Message',
    desc: 'Send after delivering work so payment is clear and easy.',
    text: `Write a polite invoice message to a client.

Client name: [name]
My name/business: [name]
Invoice number: [INV-0001]
Work delivered: [e.g., 10 Instagram posts + captions, delivered on 12 Aug]
Amount due: [₹ amount]
Advance already paid (if any): [₹ amount or none]
Payment methods: [UPI ID: yourname@bank / bank transfer / cash]
Due date: [date]
Invoice PDF attached: [yes/no]

Output:
1. A short WhatsApp version (under 70 words) with the amount and UPI ID clearly on separate lines.
2. A slightly more formal email version with a subject line.
Tone: friendly, clear, zero apologising for asking for money. Add one line inviting them to share payment screenshot once done.`,
  },
  {
    id: 'p18', category: 'Money', title: 'Payment Reminder (Polite → Firm)',
    desc: 'Use when a payment is late. Escalate step by step.',
    text: `Write 3 payment reminder messages for an overdue invoice, escalating politely.

Client: [name]
Work delivered: [description, date]
Invoice: [number], amount [₹ amount], due date [date]
Days overdue: [number]
Previously reminded: [yes/no, how many times]
Payment link/UPI: [UPI ID]

Version 1 (friendly, for 1–7 days late): assumes they just forgot; restates invoice and UPI clearly.
Version 2 (firm, for 8–21 days late): mentions the due date, asks for a specific payment date, offers to split payment if genuinely needed.
Version 3 (final notice, 21+ days): clearly states work will pause / further work and file handover will be withheld until payment is cleared, and that you may use the marketplace dispute process if applicable. Still professional — no abuse or threats.

Keep each under 90 words. Remind me to keep copies of all messages as records.`,
  },
  {
    id: 'p19', category: 'Money', title: 'Testimonial & Referral Request',
    desc: 'Reviews and referrals are how freelance income grows without ads.',
    text: `Write a short, warm message to a happy client asking for (a) a testimonial and (b) a referral.

Client name: [name]
Work I did: [e.g., redesigned their resume; they got 3 interview calls]
How long ago delivered: [e.g., last week]

Part 1: Ask for a 2–3 line review I can show other clients. Give them 3 easy prompts: What problem were you facing? What changed after my work? Would you recommend me?
Part 2: Ask if they know 1 person (friend, colleague or another business) who needs [my service]. Offer a thank-you: [e.g., 10% off their next order / a free small design].
Part 3: Tell them I will send a ready draft review they can edit, if they prefer.
Keep the whole message under 100 words. Give me the "ready draft review" too.`,
  },
  {
    id: 'p20', category: 'Money', title: 'Reply to "Too Expensive" / Price Negotiation',
    desc: 'Hold your price without losing the client.',
    text: `A client says my price is too high. Help me reply.

Service: [e.g., one-page website]
My price: [₹ amount]
Client's budget: [₹ amount or "didn't say"]
What is included: [deliverables and value — e.g., mobile-friendly design, WhatsApp button, 2 revisions, 1 year free small updates]
Why I cannot go lower: [my costs/time — e.g., takes 2 days plus domain setup help]
First-time discount I can offer if needed: [e.g., 10% or reduced scope]

Write a friendly reply that:
1. Thanks them and does not apologise for the price.
2. Briefly restates the value they get.
3. Offers 2 options: (a) a reduced-scope version that fits [their budget] with [fewer items], or (b) the full version with [small payment plan / advance].
4. Keeps the door open if neither works.
Under 110 words, confident and helpful — no desperation.`,
  },
  {
    id: 'p21', category: 'Planning', title: 'Weekly Review & Next Week Plan',
    desc: 'Do this every Sunday evening — 10 minutes that keeps you focused.',
    text: `Act as my business coach for a solo freelancer trying to earn for MCA fees, a laptop and a phone. Be practical, honest and encouraging.

This week's numbers:
- Money received: [₹ amount]
- Pending payments: [list client/invoice/amount]
- New outreach messages sent: [number]
- Replies received: [number]
- Jobs delivered: [what]
- Hours worked: [approx.]
- Problems faced: [describe]
- Next week's available hours: [e.g., 2 hours/day]

Give me:
1. 3 truths: what clearly worked, what wasted time, and one money leak.
2. Top 3 priorities for next week (each with a specific number, e.g., "Send 40 outreach messages").
3. A simple day-by-day plan that fits my available hours.
4. 2 follow-ups due next week (clients/invoices).
5. One small task to reduce my fees/laptop/phone cost (scholarship check, price rise, etc.).
Keep it under 250 words, no fluff.`,
  },
  {
    id: 'p22', category: 'Planning', title: 'Daily 3-Priority Plan',
    desc: 'Use every morning when you feel overwhelmed by too many options.',
    text: `I have a limited number of hours today and I want to earn money honestly through freelance work. Give me a focused plan.

Today's available time: [e.g., 3 hours: 6pm–9pm]
My current services: [e.g., resume writing, social media posts]
Pending tasks: [list — leads to follow up, work to deliver, invoices to send, learning]
Energy level: [low / normal / high]
Today's date and any deadlines: [date, deadlines]

Return:
1. The ONE most important task that brings money closest (do first).
2. Two supporting tasks.
3. Three quick 5-minute tasks (messages/reminders).
4. One thing I should NOT do today (distraction).
5. Exact time blocks for my available time, with a 10-minute break.
6. A 1-line motivational nudge grounded in reality — no hype.
Also give me a WhatsApp-ready message drafts ONLY if a follow-up is listed.`,
  },
  {
    id: 'p23', category: 'Planning', title: 'Learn a Skill in 7 Days (Free Resources Only)',
    desc: 'Use before selling a new service so you can deliver quality.',
    text: `Create a 7-day self-study plan to learn [skill] well enough to deliver a basic paid task for a client.

My background: [what I already know]
Time per day: [e.g., 90 minutes]
Budget: ₹0 (free resources only)
My laptop/phone: Windows PC with internet

Include:
1. Days 1–7: each day's specific topic, one free resource type to search for (YouTube / freeCodeCamp / Google Skillshop / docs), and a 30-minute hands-on practice task.
2. Day 3 and Day 6: a small mini-project to prove the skill (e.g., "redesign one sample resume for a fictional person").
3. Day 7: a checklist of 6 quality standards to self-review my work before charging a client.
4. 5 common beginner mistakes in this skill.
5. A realistic statement of what I can and cannot charge for after 7 days.
Do not promise mastery — focus on delivering one small, useful task safely.`,
  },
  {
    id: 'p24', category: 'Sales', title: 'Practice Samples for Your Portfolio (Spec Work)',
    desc: 'Make 2–3 impressive sample pieces for imaginary clients before you have real clients.',
    text: `I am starting a freelance service and have no real clients yet. Help me create practice portfolio samples (make-believe clients, clearly labelled as concept work).

Service: [e.g., social media post packs / resume writing / logo design]
My strongest skills: [list]
Niche I want to target: [e.g., cafés and tiffin services / freshers looking for IT jobs]

Create:
1. 3 fictional but realistic client scenarios in my niche, each with a name, location, customer type and a specific problem.
2. For each scenario: the complete sample deliverable in text form (e.g., 3 sample captions + design brief; or a full sample resume for a fictional person with all details invented).
3. A short "case study" line for each sample: Problem → What I made → Result the client can expect.
4. A checklist of 6 things that make a sample look professional (consistency, spelling, resolution, etc.).
5. A 2-line bio I can use on Fiverr/Upwork/Instagram for this service.
Never use real brands, real people's data or fake reviews.`,
  },
  {
    id: 'p25', category: 'Outreach', title: 'Instagram / WhatsApp Status Post to Get Your First Client',
    desc: 'Tell your own network what you do — most first clients come from people who already know you.',
    text: `Write 3 short posts (for WhatsApp status, Instagram story/caption, and a college group) announcing that I am available for freelance work.

What I do: [e.g., resume + cover letter writing, social media posts for small shops]
Who I help: [e.g., students & job-seekers; local businesses]
My offer for the first 5 clients: [e.g., 20% off / free minor revision]
Proof: [sample link or "I will share samples on request"]
Contact: [WhatsApp number / DM]
Languages: [English / Telugu / Hindi]

Rules for each post:
- Under 60 words, friendly and modest (no "huge income" promises).
- One clear call to action: "Message me for samples" or "Share this with a friend who needs it".
- 3–5 relevant hashtags for Instagram.
- Do NOT claim results I have not achieved yet.`,
  },
  {
    id: 'p26', category: 'Sales', title: 'Turn One-Off Clients into a Monthly Retainer',
    desc: 'Recurring income is what makes fees and savings predictable.',
    text: `Help me pitch a monthly retainer to a past or current client.

Client: [name, business type]
Work I already did for them: [describe, and how it helped]
Their likely ongoing need: [e.g., 12 social posts monthly / 4 articles / weekly data updates]
My proposed package: [e.g., 12 posts + captions + 2 revisions per post + monthly calendar]
Monthly price: [₹ amount] — compared with my one-off price of [₹ amount]
What is NOT included: [e.g., paid ads, reel shooting, extra posts at ₹X each]
Payment terms: [e.g., payable by 5th of every month]
Contract length: [e.g., 1 month trial, then monthly]

Output:
1. A WhatsApp message under 120 words proposing the retainer with the benefit focused on the client (consistency, saved time, more enquiries).
2. A simple one-page proposal outline: scope, deliverables, timeline, price, payment terms, my and their responsibilities, cancellation notice.
3. Three common client objections ("too costly", "let me think") and short, polite replies.
Keep expectations clear and honest.`,
  },
  {
    id: 'p27', category: 'Delivery', title: 'Student Developer Portfolio Website Prompt (for OpenCode / AI)',
    desc: 'Paste this into OpenCode or any AI coding tool to build a mobile-friendly portfolio with your real skills, ₹ starting prices, demos and a contact form.',
    text: `Build a mobile-friendly portfolio website for a student developer in India offering: websites (one-page and portfolio sites), chatbots and virtual assistant setup, AI agents, assistants and small custom tools, typing and document formatting, translation (Google Translate first pass + human review, Telugu/Hindi ↔ English), and browser apps / simple games built with AI tools like OpenCode.

Use HTML, CSS and JavaScript only (no frameworks, no external libraries or CDNs, no tracking).
Sections: Home, Services, Starting prices in ₹, Demo projects, About me, Contact.
- Services with plain-English descriptions and honest beginner starting prices in ₹.
- Demo projects clearly labelled as demos (2 demo websites, 1 demo chatbot, 1 small browser game prototype) with working links.
- A contact form (name, email/phone, service, message) that works without a backend, with clear comments explaining how to connect it to Netlify Forms / Formspree / Web3Forms or a WhatsApp link.
- No fake reviews, no fake testimonials, no made-up years of experience or client names.
- Accessible, fast and responsive at 360px width; clean modern design.
- Include meta title/description, a favicon and ready-to-edit placeholders for my real name, phone/WhatsApp and UPI ID (do not invent them).

After the code, explain in simple steps: (1) how to preview index.html, (2) how to make the contact form send messages to my email, (3) how to host the site free on Netlify Drop or Cloudflare Pages, (4) how to add it to Google Search Console.`,
  },
  {
    id: 'p28', category: 'Delivery', title: 'Demo Chatbot for a Local Business (Single HTML File)',
    desc: 'Build a real working demo chatbot with no API keys. Great portfolio piece to show clients.',
    text: `Build a small demo FAQ chatbot as a single HTML file (HTML + CSS + JavaScript only, no external libraries, works offline by double-clicking the file).

Business (fictional demo): [e.g., Sri Tiffin Centre, a small tiffin service in Vijayawada]
Purpose: answer the 8–10 most common customer questions and hand serious enquiries to WhatsApp.
FAQ data (make realistic fictional answers; mark clearly as demo):
- Timings, menu/prices, delivery area, how to order, payment options, party orders, contact.
Chatbot behaviour:
1. Show 4–6 quick-reply buttons for common questions at the start.
2. Match typed questions with simple keyword matching (no AI API) and answer ONLY from the FAQ list.
3. If there is no match, say: "Sorry, I don't know that yet — please contact us on WhatsApp." and show a WhatsApp button with a pre-filled message.
4. Never invent prices, offers, refund policies or availability.
5. Mobile-friendly chat UI, accessible, keyboard friendly, and a visible label "Demo chatbot — sample answers only".
After the code, list how I would replace the FAQ for a real client, and what the bot can and cannot do. No API keys in the code.`,
  },
  {
    id: 'p29', category: 'Sales', title: 'Fiverr Gig: "I will build a mobile-friendly one-page website"',
    desc: 'Ready-to-edit gig for your first website listing, with packages, FAQs and honest positioning.',
    text: `Write a Fiverr gig for a student developer in India.

Gig title: I will build a mobile-friendly one-page website
What buyers get: a clean one-page website (HTML/CSS/JS) with their services, photos/gallery, WhatsApp and call buttons, location map, contact/enquiry form and basic SEO meta tags. Delivered as a live link hosted free on [Netlify / Cloudflare Pages] plus the source files.
My real situation: student developer, no paid orders yet — do NOT invent reviews, "150+ projects" or years of experience. I have 2 demo websites and 1 demo chatbot as samples.
Starting price: ₹[amount] / $[amount]
Delivery time: [e.g., 3 days]
Revisions: [e.g., 2]

Output:
1. Title (under 80 characters) and 5 search tags.
2. "About this gig" description (about 250 words): who it is for (local shops, coaching centres, freelancers), what's included, how I work (ask questions → build → 1–2 reviews → go live), what's NOT included.
3. Three simple package ideas: Basic (one-page), Standard (+ more sections/photo gallery), Premium (+ setup + minor changes for 2 weeks).
4. 5 FAQs with short honest answers (do you buy domain? what do I need to provide? do you write the text? do you handle hosting? how many revisions?).
5. Buyer requirements checklist.
6. A note telling me to check Fiverr's rules before adding any external demo link in the description or messages. No fake claims, no guaranteed Google ranking.`,
  },
  {
    id: 'p30', category: 'Sales', title: 'Fiverr / Upwork Gig: AI Chatbot & Simple AI Assistant Setup',
    desc: 'Sell a small, clearly-scoped chatbot or AI assistant setup without overpromising.',
    text: `Write a gig / service listing for a student developer offering a simple AI chatbot or virtual assistant setup for small businesses in India.

The offer: set up an FAQ chatbot (website widget or WhatsApp-friendly) that answers common questions from a list the client provides, and passes serious enquiries to the owner's WhatsApp/phone.
What is NOT included: custom AI model training, guaranteed sales/leads, 24/7 human support, collecting payments. Say so clearly.
Client provides: their FAQ list, contact number, brand colours/logo (optional), and their own accounts/API keys where required — I never ask for passwords, OTPs or bank details.
Starting price: ₹[amount] / $[amount]; Delivery: [e.g., 3 days]; Revisions: [e.g., 2]; Support: [e.g., 7 days of small fixes].

Output:
1. Title (under 80 characters) and 5 tags.
2. A 200–250 word description in simple English with "What you get" bullets and "Who this is for" (cafés, coaching centres, tiffin services, boutiques, clinics).
3. Three packages: Basic (FAQ bot), Standard (FAQ bot + lead form/handover), Premium (bot + installation help + 1 month of answer updates).
4. 5 FAQs, buyer requirements, and a short message I can send to a local business offering a free 3-question demo bot made for them.
Rules: no fake "AI will double your sales" promises, no fake reviews, no jargon.`,
  },
  {
    id: 'p31', category: 'Sales', title: 'List Your Browser Game / App Prototype (itch.io & Gumroad)',
    desc: 'Write an honest product page for a game or app prototype you built with AI tools.',
    text: `Write an honest product listing for a small browser game or app prototype I built with AI coding tools (OpenCode).

Product name: [name]
Type: [e.g., a 30-second memory game / quiz game / simple expense tracker app prototype]
What it does: [2–3 lines]
How it works: [controls, one round length, features]
Built with: HTML, CSS and JavaScript (works in mobile browser)
Known limits: [e.g., no online leaderboard yet, single-player, saves only in this browser]
Play link: [itch.io / my portfolio link]
Price: [Free / ₹ amount — paid download optional]
What I actually made: it is a prototype built while learning, clearly labelled as a demo.

Output:
1. itch.io page: short tagline, description (about 150 words), "How to play", "What's coming next (optional)", 5 tags, and 3 screenshot suggestions.
2. Gumroad version (if I want to sell the source template): product title, 100-word description, what's included (HTML/CSS/JS files, README, 1 sample), what's not, refund note, and price suggestion for Indian buyers.
3. A README section for the source files.
Rules: no fake download counts, no fake reviews, no "revolutionary AI", no promises I cannot keep. Check the platform's age and payout rules before selling.`,
  },
  {
    id: 'p32', category: 'Delivery', title: 'Google Translate Quality Check (Deliver Natural Translation)',
    desc: 'Paste your Google Translate output and make it natural, accurate and ready for the client.',
    text: `You are a careful human-quality translator. Improve this rough Google Translate output before I deliver it to a client.

Source language: [e.g., English]
Target language: [e.g., Telugu / Hindi]
Audience: [e.g., customers in Andhra Pradesh / college students / office notice board]
Tone: [formal / friendly / simple everyday language]
Text to keep unchanged: [names, brand names, numbers, prices, dates, addresses]

Google Translate output:
[paste the raw output here]

Do this:
1. Fix literal translations, wrong idioms and unnatural word order so it sounds like a native speaker wrote it.
2. Keep every number, name, date, price and fact exactly the same. Do not add or remove information.
3. Keep sentences simple; for subtitles, keep each line under 42 characters.
4. Mark any phrase you are unsure about with [CHECK: reason] instead of guessing.
5. After the translated text, list up to 5 terms that need the client's confirmation.
Do not deliver marketing fluff or change the original meaning. Show the final translation first, then the notes.`,
  },
];
