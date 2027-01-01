'use strict';

/* EarnStudio: Goals, Income, Clients (pipeline) and Invoices. */

function addDays(dateStr, days) {
  const d = parseDate(dateStr) || new Date();
  d.setDate(d.getDate() + days);
  return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
}

/* ======================================================================
   GOALS
   ====================================================================== */
function renderGoals(root) {
  root.appendChild(viewHead('Goals & savings targets',
    'Set what you are saving for. When you log income, assign it to a goal and progress updates automatically.',
    [h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openGoalModal() }, '＋ Add goal')]
  ));

  if (!state.goals.length) {
    root.appendChild(h('div', { class: 'card empty' },
      h('div', { class: 'empty-emoji' }, '🎯'),
      h('h3', null, 'No goals yet'),
      h('p', null, 'Start with the three things you need. You can change amounts and dates any time.'),
      h('div', { class: 'chip-row' },
        GOAL_PRESETS.map((p) => h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openGoalModal(null, p) }, (GOAL_CATS[p.category] || {}).emoji + ' Add ' + p.title))
      )
    ));
  } else {
    const totalTarget = sum(state.goals.map((g) => g.target_amount));
    const totalSaved = sum(state.goals.map((g) => g.saved_amount));
    const totalRemaining = Math.max(totalTarget - totalSaved, 0);
    const overallPct = totalTarget > 0 ? Math.min(100, Math.round((totalSaved / totalTarget) * 100)) : 0;
    const bar = h('div', { class: 'progress-bar' });
    bar.style.width = overallPct + '%';
    root.appendChild(h('div', { class: 'card card-pad', style: null },
      h('div', { class: 'goal-amounts' },
        h('div', null, h('div', { class: 'stat-label' }, 'All goals combined'), h('div', { class: 'goal-saved' }, money(totalSaved) + ' ', h('span', { class: 'goal-target', style: null }, 'of ' + money(totalTarget)))),
        h('div', { class: 'small muted' }, 'Still needed: ' + money(totalRemaining))
      ),
      h('div', { class: 'progress', style: null }, bar)
    ));
    root.appendChild(h('div', { class: 'section-head' }, h('h2', null, 'Your goals')));
    root.appendChild(h('div', { class: 'goal-grid' }, state.goals.map((g) => goalCard(g, { actions: true }))));
  }

  root.appendChild(h('div', { class: 'card card-pad', style: null },
    h('h3', { style: null }, '💡 Typical costs (India, starting range)'),
    h('ul', { class: 'guide-list' },
      h('li', null, 'MCA fees depend completely on the college — government/affiliated colleges are far cheaper than private ones. Ask your college for exact fees and instalment options.'),
      h('li', null, 'A basic laptop good enough for MCA: ₹30,000 – ₹45,000 (a clean refurbished one can cost less).'),
      h('li', null, 'A basic 5G phone: ₹12,000 – ₹18,000. Wait until fees are paid and you have a cushion.'),
      h('li', null, 'Check fee reimbursement and scholarships first — see Safety & Money → Funding MCA.')
    )
  ));
}

function openGoalModal(goal = null, preset = null) {
  const isEdit = !!goal;
  const g = goal || {
    title: (preset && preset.title) || '',
    category: (preset && preset.category) || 'other',
    target_amount: '', starting_amount: '', deadline: '', note: '',
  };
  const title = h('input', { class: 'input', type: 'text', maxlength: 80, value: g.title || '', placeholder: 'e.g., MCA Fees', required: true });
  const cat = h('select', { class: 'select' }, Object.entries(GOAL_CATS).map(([k, v]) => {
    const o = h('option', { value: k }, v.emoji + ' ' + v.label);
    if (k === g.category) o.selected = true;
    return o;
  }));
  const target = h('input', { class: 'input', type: 'number', min: '1', step: '1', inputmode: 'decimal', value: g.target_amount || '', placeholder: 'e.g., 45000', required: true });
  const starting = h('input', { class: 'input', type: 'number', min: '0', step: '1', inputmode: 'decimal', value: g.starting_amount || '', placeholder: '0' });
  const deadline = h('input', { class: 'input', type: 'date', value: g.deadline || '' });
  const note = h('textarea', { class: 'textarea', maxlength: 500, rows: 2, placeholder: 'Optional note (e.g., 2nd instalment due in March)' });
  note.value = g.note || '';
  const err = h('div', { class: 'form-error' });
  const btn = h('button', { class: 'btn btn-primary', type: 'submit' }, isEdit ? 'Save changes' : 'Add goal');
  const cancel = h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Cancel');

  const form = h('form', { class: 'form' },
    field('Goal name', title),
    h('div', { class: 'form-grid' },
      field('Category', cat),
      field('Target amount (₹)', target, 'Total cost of this goal.')
    ),
    h('div', { class: 'form-grid' },
      field('Already saved (₹)', starting, 'Money you have already set aside. Income you log later and assign to this goal is added on top.'),
      field('Target date', deadline, 'Optional — but a deadline gives you a daily saving target.')
    ),
    field('Note', note),
    err,
    h('div', { class: 'form-actions' }, cancel, btn)
  );

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    const payload = {
      title: title.value.trim(), category: cat.value,
      target_amount: target.value, starting_amount: starting.value || 0,
      deadline: deadline.value || '', note: note.value.trim(),
    };
    if (!payload.title) return showFormError(err, 'Give your goal a name.');
    if (!(Number(payload.target_amount) > 0)) return showFormError(err, 'Enter a target amount greater than 0.');
    btn.disabled = true; btn.textContent = 'Saving…';
    try {
      if (isEdit) await api('/api/goals/' + goal.id, { method: 'PUT', body: payload });
      else await api('/api/goals', { method: 'POST', body: payload });
      closeModal(); toast(isEdit ? 'Goal updated' : 'Goal added'); await refresh(true);
    } catch (ex) {
      btn.disabled = false; btn.textContent = isEdit ? 'Save changes' : 'Add goal';
      if (ex.status === 401) { closeModal(); handleApiError(ex); } else showFormError(err, ex.message);
    }
  });

  openModal(isEdit ? 'Edit goal' : 'Add a goal', form);
}

async function deleteGoal(g) {
  const ok = await confirmDialog('Delete the goal "' + g.title + '"? Income entries assigned to it are kept, but become "General".', 'Delete goal');
  if (!ok) return;
  try {
    await api('/api/goals/' + g.id, { method: 'DELETE' });
    toast('Goal deleted'); await refresh(true);
  } catch (ex) { handleApiError(ex); }
}

/* ======================================================================
   INCOME
   ====================================================================== */
function renderIncome(root) {
  const received = state.income.filter((i) => i.status === 'received');
  const pending = state.income.filter((i) => i.status === 'pending');
  const thisMonth = todayStr().slice(0, 7);
  const monthReceived = sum(received.filter((i) => String(i.date || '').slice(0, 7) === thisMonth).map((i) => i.amount));

  root.appendChild(viewHead('Income',
    'Log every payment you receive or expect. Pending payments are money clients still owe you.',
    [h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openIncomeModal() }, '＋ Log income')]
  ));

  root.appendChild(h('div', { class: 'grid-3', style: null },
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '📅'), h('div', { class: 'stat-label' }, 'This month'), h('div', { class: 'stat-value' }, money(monthReceived)), h('div', { class: 'stat-sub' }, 'Received this month')),
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '💰'), h('div', { class: 'stat-label' }, 'Received (all time)'), h('div', { class: 'stat-value' }, money(sum(received.map((i) => i.amount)))), h('div', { class: 'stat-sub' }, plural(received.length, 'payment'))),
    h('div', { class: 'card stat-card' }, h('span', { class: 'stat-ico' }, '⏳'), h('div', { class: 'stat-label' }, 'Pending'), h('div', { class: 'stat-value' }, money(sum(pending.map((i) => i.amount)))), h('div', { class: 'stat-sub' }, plural(pending.length, 'payment') + ' to collect'))
  ));

  const listWrap = h('div');
  root.appendChild(h('div', { class: 'section-head' }, h('h2', null, 'Payment history')));
  const search = h('input', { class: 'input', type: 'search', placeholder: 'Search service, client, platform, notes…', value: state.incomeSearch });
  const statusSel = h('select', { class: 'select' },
    h('option', { value: 'all' }, 'All payments'),
    h('option', { value: 'received' }, 'Received only'),
    h('option', { value: 'pending' }, 'Pending only')
  );
  statusSel.value = state.incomeFilter;
  search.addEventListener('input', () => { state.incomeSearch = search.value; paint(); });
  statusSel.addEventListener('change', () => { state.incomeFilter = statusSel.value; paint(); });
  root.appendChild(h('div', { class: 'filter-row' }, search, statusSel));
  root.appendChild(listWrap);

  function paint() {
    listWrap.replaceChildren();
    const q = state.incomeSearch.trim().toLowerCase();
    const rows = state.income.filter((i) => {
      if (state.incomeFilter !== 'all' && i.status !== state.incomeFilter) return false;
      if (!q) return true;
      return [i.source, i.client, i.platform, i.method, i.goal_title, i.notes, i.date].join(' ').toLowerCase().includes(q);
    });

    if (!state.income.length) {
      listWrap.appendChild(emptyState('💰', 'No income logged yet',
        'When your first client pays you — even ₹100 — log it here and assign it to a goal.',
        h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openIncomeModal() }, '＋ Log your first payment')));
      return;
    }
    if (!rows.length) {
      listWrap.appendChild(h('div', { class: 'card empty' }, h('h3', null, 'No entries match'), h('p', null, 'Try a different search or filter.')));
      return;
    }
    const table = h('table', { class: 'data' },
      h('thead', null, h('tr', null,
        h('th', null, 'Date'), h('th', null, 'Source / Client'), h('th', null, 'Platform'), h('th', null, 'Method'),
        h('th', null, 'Goal'), h('th', null, 'Status'), h('th', { class: 'num' }, 'Amount'), h('th', { class: 'num' }, '')
      )),
      h('tbody', null, rows.map((i) => h('tr', null,
        h('td', null, fmtDate(i.date)),
        h('td', null, h('div', { class: 'cell-main' }, i.source), i.client ? h('div', { class: 'cell-sub' }, i.client) : null, i.notes ? h('div', { class: 'cell-sub' }, '📝 ' + i.notes) : null),
        h('td', null, i.platform || '—'),
        h('td', null, i.method || '—'),
        h('td', null, i.goal_title || h('span', { class: 'muted' }, 'General')),
        h('td', null, h('span', { class: 'badge ' + (i.status === 'received' ? 'badge-green' : 'badge-amber') }, i.status === 'received' ? 'Received' : 'Pending')),
        h('td', { class: 'num' }, h('span', { class: 'amount' + (i.status === 'pending' ? ' amount-pending' : '') }, money(i.amount))),
        h('td', { class: 'num' }, h('div', { class: 'row-actions' },
          h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => openIncomeModal(i) }, 'Edit'),
          h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => deleteIncome(i) }, 'Delete')
        ))
      )))
    );
    listWrap.appendChild(h('div', { class: 'card table-wrap' }, table));
  }
  paint();
}

function openIncomeModal(inc = null, preset = null) {
  const isEdit = !!inc;
  const d = inc || {
    date: todayStr(), amount: '', source: (preset && preset.source) || '', client: '',
    platform: '', method: 'UPI', status: 'received', goal_id: '', notes: '',
  };
  const platforms = ['Fiverr', 'Upwork', 'Freelancer', 'Truelancer', 'Internshala', 'Direct client', 'Local business', 'UrbanPro', 'Referral', 'WhatsApp', 'Instagram', 'Other'];
  const methods = PAY_METHODS.includes(d.method) ? PAY_METHODS : PAY_METHODS.concat([d.method]);

  const date = h('input', { class: 'input', type: 'date', value: d.date || todayStr(), required: true });
  const amount = h('input', { class: 'input', type: 'number', min: '0.01', step: '0.01', inputmode: 'decimal', value: d.amount || '', placeholder: 'e.g., 500', required: true });
  const source = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.source || '', placeholder: 'e.g., Resume writing for 2 clients', required: true });
  const client = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.client || '', placeholder: 'Optional — client name' });
  const platform = h('input', { class: 'input', type: 'text', maxlength: 60, value: d.platform || '', placeholder: 'e.g., Fiverr, Local shop, Referral', list: 'platform-list' });
  const method = h('select', { class: 'select' }, methods.map((m) => { const o = h('option', { value: m }, m); if (m === d.method) o.selected = true; return o; }));
  const status = h('select', { class: 'select' }, [['received', 'Received — money is in my account'], ['pending', 'Pending — client has not paid yet']].map(([v, label]) => { const o = h('option', { value: v }, label); if (v === d.status) o.selected = true; return o; }));
  const goal = h('select', { class: 'select' }, [h('option', { value: '' }, 'General — do not link to a goal')].concat(state.goals.map((g) => {
    const o = h('option', { value: String(g.id) }, (GOAL_CATS[g.category] || GOAL_CATS.other).emoji + ' ' + g.title);
    if (d.goal_id && String(g.id) === String(d.goal_id)) o.selected = true;
    return o;
  })));
  const notes = h('textarea', { class: 'textarea', maxlength: 500, rows: 2, placeholder: 'Optional — order details, invoice no., etc.' });
  notes.value = d.notes || '';
  const datalist = h('datalist', { id: 'platform-list' }, platforms.map((p) => h('option', { value: p })));
  const err = h('div', { class: 'form-error' });
  const btn = h('button', { class: 'btn btn-primary', type: 'submit' }, isEdit ? 'Save changes' : 'Log income');
  const cancel = h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Cancel');

  const form = h('form', { class: 'form' }, datalist,
    h('div', { class: 'form-grid' },
      field('Date received', date),
      field('Amount (₹)', amount)
    ),
    field('What did you do? (source / service)', source, 'Examples: "2 resumes", "10 social posts", "Maths tuition — April".'),
    h('div', { class: 'form-grid' },
      field('Client name', client),
      field('Where did it come from? (platform)', platform)
    ),
    h('div', { class: 'form-grid' },
      field('Payment method', method),
      field('Status', status)
    ),
    field('Assign to a goal', goal, 'Received income linked to a goal increases its saved amount.'),
    field('Notes', notes),
    err,
    h('div', { class: 'form-actions' }, cancel, btn)
  );

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    const payload = {
      date: date.value, amount: amount.value, source: source.value.trim(), client: client.value.trim(),
      platform: platform.value.trim(), method: method.value, status: status.value,
      goal_id: goal.value ? Number(goal.value) : null, notes: notes.value.trim(),
    };
    if (!payload.date) return showFormError(err, 'Pick a date.');
    if (!(Number(payload.amount) > 0)) return showFormError(err, 'Enter an amount greater than 0.');
    if (!payload.source) return showFormError(err, 'Tell us what you did (source / service).');
    btn.disabled = true; btn.textContent = 'Saving…';
    try {
      if (isEdit) await api('/api/income/' + inc.id, { method: 'PUT', body: payload });
      else await api('/api/income', { method: 'POST', body: payload });
      closeModal(); toast(isEdit ? 'Income updated' : 'Income logged 🎉'); await refresh(true);
    } catch (ex) {
      btn.disabled = false; btn.textContent = isEdit ? 'Save changes' : 'Log income';
      if (ex.status === 401) { closeModal(); handleApiError(ex); } else showFormError(err, ex.message);
    }
  });

  openModal(isEdit ? 'Edit income' : 'Log income', form);
}

async function deleteIncome(i) {
  const ok = await confirmDialog('Delete this income entry of ' + money(i.amount) + ' ("' + i.source + '")?', 'Delete entry');
  if (!ok) return;
  try {
    await api('/api/income/' + i.id, { method: 'DELETE' });
    toast('Entry deleted'); await refresh(true);
  } catch (ex) { handleApiError(ex); }
}

/* ======================================================================
   CLIENTS (pipeline)
   ====================================================================== */
function leadPayload(lead, overrides = {}) {
  return Object.assign({
    name: lead.name, contact: lead.contact || '', platform: lead.platform || '', service: lead.service || '',
    value: lead.value || 0, stage: lead.stage || 'lead', next_followup: lead.next_followup || '', notes: lead.notes || '',
  }, overrides);
}

function followupCell(lead) {
  if (!lead.next_followup) return h('span', { class: 'muted' }, '—');
  const dateText = fmtShort(lead.next_followup);
  if (lead.stage === 'won' || lead.stage === 'lost') return h('span', { class: 'muted' }, dateText);
  const d = daysUntil(lead.next_followup);
  let badge = 'badge badge-blue';
  let label = 'in ' + d + 'd';
  if (d < 0) { badge = 'badge badge-red'; label = 'Overdue ' + Math.abs(d) + 'd'; }
  else if (d === 0) { badge = 'badge badge-amber'; label = 'Today'; }
  else if (d === 1) { label = 'Tomorrow'; }
  return h('div', null, h('span', { class: badge }, label), h('div', { class: 'cell-sub' }, dateText));
}

function renderClients(root) {
  const open = state.leads.filter((l) => !['won', 'lost'].includes(l.stage));
  const won = state.leads.filter((l) => l.stage === 'won');
  const lost = state.leads.filter((l) => l.stage === 'lost');
  const pipelineValue = sum(open.map((l) => l.value));
  const wonValue = sum(won.map((l) => l.value));

  root.appendChild(viewHead('Clients & leads',
    'Track everyone you contact. Follow up on time — most freelance money is lost by not following up.',
    [
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: () => setView('toolkit') }, 'Get outreach prompts'),
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openLeadModal() }, '＋ Add client'),
    ]
  ));

  root.appendChild(h('div', { class: 'grid-4', style: null },
    h('div', { class: 'card stat-card' }, h('div', { class: 'stat-label' }, 'Open leads'), h('div', { class: 'stat-value' }, String(open.length)), h('div', { class: 'stat-sub' }, plural(won.length, 'client') + ' won · ' + lost.length + ' lost')),
    h('div', { class: 'card stat-card' }, h('div', { class: 'stat-label' }, 'Pipeline value'), h('div', { class: 'stat-value' }, money(pipelineValue)), h('div', { class: 'stat-sub' }, 'Quoted to open leads')),
    h('div', { class: 'card stat-card' }, h('div', { class: 'stat-label' }, 'Won value'), h('div', { class: 'stat-value' }, money(wonValue)), h('div', { class: 'stat-sub' }, 'Quotes marked Won')),
    h('div', { class: 'card stat-card' }, h('div', { class: 'stat-label' }, 'Follow-ups due'), h('div', { class: 'stat-value' }, String(open.filter((l) => l.next_followup && daysUntil(l.next_followup) <= 0).length)), h('div', { class: 'stat-sub' }, 'Today or overdue'))
  ));

  root.appendChild(h('div', { class: 'section-head' }, h('h2', null, 'Your pipeline')));
  if (!state.leads.length) {
    root.appendChild(emptyState('🤝', 'No clients or leads yet',
      'Add every shop, person or business you want to work with. Even 10 leads in the table makes outreach feel real.',
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openLeadModal() }, '＋ Add your first client')));
    return;
  }

  const table = h('table', { class: 'data' },
    h('thead', null, h('tr', null,
      h('th', null, 'Client'), h('th', null, 'Service'), h('th', { class: 'num' }, 'Quoted'), h('th', null, 'Stage'),
      h('th', null, 'Follow-up'), h('th', null, 'Notes'), h('th', { class: 'num' }, '')
    )),
    h('tbody', null, state.leads.map((lead) => {
      const stageSel = h('select', { class: 'select', 'aria-label': 'Stage for ' + lead.name },
        LEAD_STAGES.map((s) => { const o = h('option', { value: s.id }, s.label); if (s.id === lead.stage) o.selected = true; return o; })
      );
      stageSel.addEventListener('change', async () => {
        const previous = lead.stage;
        try {
          await api('/api/leads/' + lead.id, { method: 'PUT', body: leadPayload(lead, { stage: stageSel.value }) });
          toast('Stage updated'); await refresh(true);
        } catch (ex) {
          stageSel.value = previous;
          handleApiError(ex);
        }
      });
      return h('tr', null,
        h('td', null, h('div', { class: 'cell-main' }, lead.name), lead.contact ? h('div', { class: 'cell-sub' }, lead.contact) : null, lead.platform ? h('div', { class: 'cell-sub' }, 'via ' + lead.platform) : null),
        h('td', null, lead.service || '—'),
        h('td', { class: 'num' }, lead.value ? money(lead.value) : '—'),
        h('td', null, stageSel),
        h('td', null, followupCell(lead)),
        h('td', null, lead.notes ? h('span', { class: 'small muted', title: lead.notes }, lead.notes.length > 40 ? lead.notes.slice(0, 40) + '…' : lead.notes) : '—'),
        h('td', { class: 'num' }, h('div', { class: 'row-actions' },
          h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => openLeadModal(lead) }, 'Edit'),
          h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => deleteLead(lead) }, 'Delete')
        ))
      );
    }))
  );
  root.appendChild(h('div', { class: 'card table-wrap' }, table));
}

function openLeadModal(lead = null) {
  const isEdit = !!lead;
  const d = lead || { name: '', contact: '', platform: '', service: '', value: '', stage: 'lead', next_followup: '', notes: '' };
  const platforms = ['WhatsApp', 'Instagram', 'Fiverr', 'Upwork', 'Freelancer', 'UrbanPro', 'LinkedIn', 'Referral', 'Local visit', 'Other'];
  const name = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.name || '', placeholder: 'Person or business name', required: true });
  const contact = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.contact || '', placeholder: 'Phone / email / @handle' });
  const platform = h('input', { class: 'input', type: 'text', maxlength: 60, value: d.platform || '', placeholder: 'Where you found them', list: 'lead-platform-list' });
  const service = h('input', { class: 'input', type: 'text', maxlength: 100, value: d.service || '', placeholder: 'e.g., Social media posts', list: 'lead-service-list' });
  const value = h('input', { class: 'input', type: 'number', min: '0', step: '1', inputmode: 'decimal', value: d.value || '', placeholder: 'e.g., 1500' });
  const stage = h('select', { class: 'select' }, LEAD_STAGES.map((s) => { const o = h('option', { value: s.id }, s.label); if (s.id === d.stage) o.selected = true; return o; }));
  const followup = h('input', { class: 'input', type: 'date', value: d.next_followup || '' });
  const notes = h('textarea', { class: 'textarea', maxlength: 500, rows: 2, placeholder: 'What did they say? What do they need?' });
  notes.value = d.notes || '';
  const datalists = [
    h('datalist', { id: 'lead-platform-list' }, platforms.map((p) => h('option', { value: p }))),
    h('datalist', { id: 'lead-service-list' }, SERVICES.map((s) => h('option', { value: s.title }))),
  ];
  const err = h('div', { class: 'form-error' });
  const btn = h('button', { class: 'btn btn-primary', type: 'submit' }, isEdit ? 'Save changes' : 'Add client');
  const cancel = h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Cancel');

  const form = h('form', { class: 'form' }, datalists,
    h('div', { class: 'form-grid' },
      field('Client name', name),
      field('Contact (phone / email / handle)', contact)
    ),
    h('div', { class: 'form-grid' },
      field('Platform', platform),
      field('Service they need', service)
    ),
    h('div', { class: 'form-grid-3' },
      field('Quoted value (₹)', value),
      field('Stage', stage),
      field('Next follow-up', followup)
    ),
    field('Notes', notes),
    err,
    h('div', { class: 'form-actions' }, cancel, btn)
  );

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    const payload = {
      name: name.value.trim(), contact: contact.value.trim(), platform: platform.value.trim(), service: service.value.trim(),
      value: value.value || 0, stage: stage.value, next_followup: followup.value || '', notes: notes.value.trim(),
    };
    if (!payload.name) return showFormError(err, 'Enter the client name.');
    btn.disabled = true; btn.textContent = 'Saving…';
    try {
      if (isEdit) await api('/api/leads/' + lead.id, { method: 'PUT', body: payload });
      else await api('/api/leads', { method: 'POST', body: payload });
      closeModal(); toast(isEdit ? 'Client updated' : 'Client added'); await refresh(true);
    } catch (ex) {
      btn.disabled = false; btn.textContent = isEdit ? 'Save changes' : 'Add client';
      if (ex.status === 401) { closeModal(); handleApiError(ex); } else showFormError(err, ex.message);
    }
  });

  openModal(isEdit ? 'Edit client' : 'Add a client / lead', form);
}

async function deleteLead(lead) {
  const ok = await confirmDialog('Delete "' + lead.name + '" from your pipeline?', 'Delete client');
  if (!ok) return;
  try {
    await api('/api/leads/' + lead.id, { method: 'DELETE' });
    toast('Client deleted'); await refresh(true);
  } catch (ex) { handleApiError(ex); }
}

/* ======================================================================
   INVOICES
   ====================================================================== */
function invoicePayload(inv, overrides = {}) {
  return Object.assign({
    client_name: inv.client_name, client_contact: inv.client_contact || '', issue_date: inv.issue_date,
    due_date: inv.due_date || '', items: (inv.items || []).map((it) => ({ desc: it.desc, qty: it.qty, rate: it.rate })),
    notes: inv.notes || '', status: inv.status || 'draft',
  }, overrides);
}

function renderInvoices(root) {
  root.appendChild(viewHead('Invoices',
    'Create a clean invoice, then Print / Save as PDF and send it on WhatsApp or email. Money is still yours to collect — mark it paid when it arrives.',
    [h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openInvoiceModal() }, '＋ New invoice')]
  ));

  if (!state.invoices.length) {
    root.appendChild(emptyState('🧾', 'No invoices yet',
      'A simple invoice makes you look professional and avoids payment confusion. Create one in 30 seconds.',
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => openInvoiceModal() }, '＋ Create your first invoice')));
    return;
  }

  const table = h('table', { class: 'data' },
    h('thead', null, h('tr', null,
      h('th', null, 'Invoice'), h('th', null, 'Client'), h('th', null, 'Issued'), h('th', null, 'Due'),
      h('th', { class: 'num' }, 'Total'), h('th', null, 'Status'), h('th', { class: 'num' }, '')
    )),
    h('tbody', null, state.invoices.map((inv) => {
      const st = INVOICE_STATUS[inv.status] || INVOICE_STATUS.draft;
      const actions = h('div', { class: 'row-actions' },
        h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => viewInvoice(inv) }, 'View / Print'),
        inv.status !== 'paid' ? h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => markInvoicePaid(inv) }, 'Mark paid') : null,
        h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => openInvoiceModal(inv) }, 'Edit'),
        h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => deleteInvoice(inv) }, 'Delete')
      );
      return h('tr', null,
        h('td', null, h('div', { class: 'cell-main' }, inv.number)),
        h('td', null, h('div', { class: 'cell-main' }, inv.client_name), inv.client_contact ? h('div', { class: 'cell-sub' }, inv.client_contact) : null),
        h('td', null, fmtDate(inv.issue_date)),
        h('td', null, inv.due_date ? fmtDate(inv.due_date) : '—'),
        h('td', { class: 'num' }, h('span', { class: 'amount' }, money(inv.total))),
        h('td', null, h('span', { class: st.badge }, st.label)),
        h('td', { class: 'num' }, actions)
      );
    }))
  );
  root.appendChild(h('div', { class: 'card table-wrap' }, table));
}

function openInvoiceModal(inv = null) {
  const isEdit = !!inv;
  const d = inv || {
    client_name: '', client_contact: '', issue_date: todayStr(), due_date: addDays(todayStr(), 7),
    items: [{ desc: '', qty: 1, rate: '' }], notes: '', status: 'draft',
  };
  const clientName = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.client_name || '', placeholder: 'Client or business name', required: true });
  const clientContact = h('input', { class: 'input', type: 'text', maxlength: 80, value: d.client_contact || '', placeholder: 'Phone / email (optional)' });
  const issueDate = h('input', { class: 'input', type: 'date', value: d.issue_date || todayStr(), required: true });
  const dueDate = h('input', { class: 'input', type: 'date', value: d.due_date || '' });
  const status = h('select', { class: 'select' }, Object.entries(INVOICE_STATUS).map(([k, v]) => { const o = h('option', { value: k }, v.label); if (k === d.status) o.selected = true; return o; }));
  const notes = h('textarea', { class: 'textarea', maxlength: 800, rows: 2, placeholder: 'Payment terms, bank/UPI note, thank-you line…' });
  notes.value = d.notes || '';

  const rowsBox = h('div', { class: 'item-rows' });
  const totalEl = h('b', null, '₹0');

  function recalc() {
    let total = 0;
    rowsBox.querySelectorAll('.item-row').forEach((row) => {
      const q = parseFloat(row.querySelector('.item-qty').value) || 0;
      const r = parseFloat(row.querySelector('.item-rate').value) || 0;
      total += q * r;
    });
    totalEl.textContent = money(total);
  }

  function addRow(item = { desc: '', qty: 1, rate: '' }) {
    const desc = h('input', { class: 'input item-desc', type: 'text', maxlength: 120, value: item.desc || '', placeholder: 'Service or item description' });
    const qty = h('input', { class: 'input item-qty', type: 'number', min: '0.01', step: '0.01', inputmode: 'decimal', value: item.qty === '' || item.qty === undefined ? 1 : String(item.qty), title: 'Quantity', 'aria-label': 'Quantity' });
    const rate = h('input', { class: 'input item-rate', type: 'number', min: '0', step: '0.01', inputmode: 'decimal', value: item.rate === '' || item.rate === undefined ? '' : String(item.rate), placeholder: 'Rate ₹', title: 'Rate', 'aria-label': 'Rate' });
    const remove = h('button', { class: 'icon-btn item-remove', type: 'button', title: 'Remove item', 'aria-label': 'Remove item' }, '✕');
    const row = h('div', { class: 'item-row' }, desc, qty, rate, remove);
    remove.addEventListener('click', () => {
      row.remove();
      if (!rowsBox.querySelector('.item-row')) addRow();
      recalc();
    });
    [qty, rate].forEach((inp) => inp.addEventListener('input', recalc));
    rowsBox.appendChild(row);
    recalc();
  }

  const addBtn = h('button', { class: 'btn btn-ghost btn-sm', type: 'button', onclick: () => addRow() }, '＋ Add item');
  const err = h('div', { class: 'form-error' });
  const btn = h('button', { class: 'btn btn-primary', type: 'submit' }, isEdit ? 'Save changes' : 'Create invoice');
  const cancel = h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Cancel');

  const form = h('form', { class: 'form' },
    h('div', { class: 'form-grid' },
      field('Client / business name', clientName),
      field('Client contact', clientContact)
    ),
    h('div', { class: 'form-grid-3' },
      field('Issue date', issueDate),
      field('Due date', dueDate),
      field('Status', status)
    ),
    h('div', { class: 'field' },
      h('span', { class: 'field-label' }, 'Items'),
      rowsBox,
      h('div', null, addBtn)
    ),
    h('div', { class: 'item-total' }, h('span', null, 'Invoice total'), totalEl),
    field('Notes / payment terms', notes),
    err,
    h('div', { class: 'form-actions' }, cancel, btn)
  );

  (d.items && d.items.length ? d.items : [{ desc: '', qty: 1, rate: '' }]).forEach((it) => addRow(it));

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showFormError(err, '');
    const items = [];
    let bad = '';
    rowsBox.querySelectorAll('.item-row').forEach((row, idx) => {
      const desc = row.querySelector('.item-desc').value.trim();
      const qtyRaw = row.querySelector('.item-qty').value;
      const rateRaw = row.querySelector('.item-rate').value;
      const qty = parseFloat(qtyRaw);
      const rate = rateRaw === '' ? 0 : parseFloat(rateRaw);
      if (!desc && rateRaw === '' && (!qtyRaw || qty === 1)) return; // untouched blank row
      if (!desc) bad = 'Item ' + (idx + 1) + ' needs a description.';
      else if (!(qty > 0)) bad = 'Item ' + (idx + 1) + ' needs a quantity greater than 0.';
      else if (!(rate >= 0)) bad = 'Item ' + (idx + 1) + ' needs a valid rate.';
      items.push({ desc, qty, rate });
    });
    if (bad) return showFormError(err, bad);
    if (!items.length) return showFormError(err, 'Add at least one item with a description.');
    const payload = {
      client_name: clientName.value.trim(), client_contact: clientContact.value.trim(),
      issue_date: issueDate.value, due_date: dueDate.value || '',
      items, notes: notes.value.trim(), status: status.value,
    };
    if (!payload.client_name) return showFormError(err, 'Enter the client name.');
    if (!payload.issue_date) return showFormError(err, 'Pick the issue date.');
    btn.disabled = true; btn.textContent = 'Saving…';
    try {
      if (isEdit) await api('/api/invoices/' + inv.id, { method: 'PUT', body: payload });
      else await api('/api/invoices', { method: 'POST', body: payload });
      closeModal(); toast(isEdit ? 'Invoice updated' : 'Invoice created'); await refresh(true);
      if (!isEdit) {
        const fresh = state.invoices.find((x) => x.client_name === payload.client_name);
        if (fresh) viewInvoice(fresh);
      }
    } catch (ex) {
      btn.disabled = false; btn.textContent = isEdit ? 'Save changes' : 'Create invoice';
      if (ex.status === 401) { closeModal(); handleApiError(ex); } else showFormError(err, ex.message);
    }
  });

  openModal(isEdit ? 'Edit invoice ' + (inv.number || '') : 'New invoice', form, { size: 'lg' });
}

function viewInvoice(inv) {
  const p = state.profile || {};
  const bizName = p.business_name || p.name || 'Your name';
  const contactLines = [];
  if (p.email) contactLines.push(p.email);
  if (p.phone) contactLines.push(p.phone);

  const rows = (inv.items || []).map((it, idx) => h('tr', null,
    h('td', null, String(idx + 1)),
    h('td', null, it.desc),
    h('td', { class: 'inv-right' }, String(it.qty)),
    h('td', { class: 'inv-right' }, money(it.rate)),
    h('td', { class: 'inv-right' }, money(Number(it.qty) * Number(it.rate)))
  ));

  // Payment details: UPI ID text always when saved; the QR block only when BOTH UPI ID and QR exist.
  const payLines = [];
  if (p.upi_id) payLines.push('Pay via UPI: ' + p.upi_id);
  else payLines.push('Add your UPI ID in Settings so it appears on invoices.');
  const showQr = !!(p.has_qr && p.upi_id);
  const payDetails = h('div', { class: 'inv-notes' + (showQr ? ' inv-notes-pay' : '') },
    h('b', null, 'Payment details'),
    h('div', { class: 'inv-pay-text' }, payLines.join('\n'))
  );
  if (showQr) {
    payDetails.appendChild(h('div', { class: 'inv-pay' },
      h('img', {
        class: 'inv-qr',
        src: '/api/payment-qr?v=' + encodeURIComponent(String(p.qr_version || 0)),
        alt: 'UPI payment QR code',
      }),
      h('div', { class: 'inv-pay-info' },
        h('div', { class: 'inv-pay-title' }, 'Scan to pay via UPI'),
        h('div', { class: 'inv-pay-upi' }, 'UPI ID: ' + p.upi_id),
        h('div', { class: 'inv-pay-note' }, 'Scan this QR with any UPI app, or pay to the UPI ID above. Pay only the invoice total for agreed work. Payment is confirmed only after it appears in my UPI app — a screenshot alone is not confirmation.')
      )
    ));
  }
  if (inv.notes) payDetails.appendChild(h('div', { class: 'inv-notes-extra' }, inv.notes));

  const sheet = h('div', { class: 'invoice-sheet' },
    h('div', { class: 'inv-top' },
      h('div', null,
        h('div', { class: 'inv-biz' }, bizName),
        contactLines.length ? h('div', { class: 'inv-sub' }, contactLines.join('\n')) : null
      ),
      h('div', null,
        h('div', { class: 'inv-title' }, 'INVOICE'),
        h('div', { class: 'inv-meta' }, 'No. ' + inv.number),
        h('div', { class: 'inv-meta' }, 'Issued: ' + fmtDate(inv.issue_date)),
        h('div', { class: 'inv-meta' }, 'Due: ' + (inv.due_date ? fmtDate(inv.due_date) : 'On receipt'))
      )
    ),
    h('div', { class: 'inv-parties' },
      h('div', null, h('div', { class: 'inv-label' }, 'Bill to'), h('div', { class: 'inv-party' }, inv.client_name), inv.client_contact ? h('div', { class: 'inv-sub' }, inv.client_contact) : null),
      h('div', null, h('div', { class: 'inv-label' }, 'Pay to'), h('div', { class: 'inv-party' }, p.name || bizName), p.upi_id ? h('div', { class: 'inv-sub' }, 'UPI: ' + p.upi_id) : null)
    ),
    h('table', { class: 'inv-table' },
      h('thead', null, h('tr', null, h('th', null, '#'), h('th', null, 'Description'), h('th', { class: 'inv-right' }, 'Qty'), h('th', { class: 'inv-right' }, 'Rate'), h('th', { class: 'inv-right' }, 'Amount'))),
      h('tbody', null, rows)
    ),
    h('div', { class: 'inv-total-row' }, h('div', { class: 'inv-total-box' }, h('span', null, 'Total'), h('span', null, money(inv.total)))),
    payDetails,
    h('div', { class: 'inv-footer' }, 'Thank you for your business!')
  );

  const content = h('div', null,
    sheet,
    h('div', { class: 'inv-no-print' },
      h('button', { class: 'btn btn-ghost', type: 'button', onclick: closeModal }, 'Close'),
      h('button', { class: 'btn btn-primary', type: 'button', onclick: () => window.print() }, '🖨 Print / Save as PDF')
    )
  );
  openModal('Invoice ' + inv.number, content, { size: 'lg' });
}

async function markInvoicePaid(inv) {
  try {
    await api('/api/invoices/' + inv.id, { method: 'PUT', body: invoicePayload(inv, { status: 'paid' }) });
    const log = await confirmDialog('Invoice ' + inv.number + ' marked as paid. Log ' + money(inv.total) + ' as received income now?', 'Yes, log income', false);
    if (log) {
      const firstDesc = inv.items && inv.items[0] ? inv.items[0].desc : 'Service';
      const source = ('Invoice ' + inv.number + ' — ' + firstDesc).slice(0, 80);
      await api('/api/income', {
        method: 'POST',
        body: {
          date: todayStr(), amount: inv.total, source, client: inv.client_name, platform: 'Direct client',
          method: 'UPI', status: 'received', goal_id: null, notes: 'From ' + inv.number,
        },
      });
      toast('Payment logged to Income 🎉');
    } else {
      toast('Invoice marked as paid');
    }
    await refresh(true);
  } catch (ex) { handleApiError(ex); }
}

async function deleteInvoice(inv) {
  const ok = await confirmDialog('Delete invoice ' + inv.number + ' for ' + inv.client_name + '?', 'Delete invoice');
  if (!ok) return;
  try {
    await api('/api/invoices/' + inv.id, { method: 'DELETE' });
    toast('Invoice deleted'); await refresh(true);
  } catch (ex) { handleApiError(ex); }
}
