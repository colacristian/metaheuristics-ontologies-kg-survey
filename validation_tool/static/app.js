/* Validation tool: the page. Plain JavaScript, no library, no inline script (strict content security policy). */
(function () {
  'use strict';

  var app = document.getElementById('app');
  var S = { me: null, cfg: null, batch: null, item: null, ans: null, dirty: false, opened: false,
            status: '', returnTo: null, book: false, marks: null, armed: null };

  var STEP = {
    blind: { title: 'Blind coding of the sample', short: 'Blind coding' },
    reveal: { title: 'Compare with the label under test', short: 'Compare with the labels' },
    review: { title: 'Review of the flagged records', short: 'Flagged records' },
    adjudicate: { title: 'Adjudication of the blind codings', short: 'Disagreements between the coders' },
    confirm: { title: 'Confirmation of changed labels', short: 'Changed labels to confirm' }
  };

  // ------------------------------------------------------------ small helpers
  function h(tag, props) {
    var el = document.createElement(tag), i, k;
    props = props || {};
    for (k in props) {
      if (!Object.prototype.hasOwnProperty.call(props, k) || props[k] === null || props[k] === undefined) continue;
      if (k === 'class') el.className = props[k];
      else if (k === 'text') el.textContent = props[k];
      else if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), props[k]);
      else if (k === 'disabled' || k === 'checked') el[k] = !!props[k];
      else el.setAttribute(k, props[k]);
    }
    for (i = 2; i < arguments.length; i++) add(el, arguments[i]);
    return el;
  }
  function add(el, kid) {
    if (kid === null || kid === undefined || kid === false) return;
    if (Array.isArray(kid)) { kid.forEach(function (x) { add(el, x); }); return; }
    el.appendChild(typeof kid === 'string' ? document.createTextNode(kid) : kid);
  }
  function show() { app.textContent = ''; for (var i = 0; i < arguments.length; i++) add(app, arguments[i]); }
  function key(k) { return h('kbd', { text: k }); }

  function api(path, body) {
    var opt = { credentials: 'same-origin', headers: {} };
    if (body !== undefined) {
      opt.method = 'POST'; opt.headers['Content-Type'] = 'application/json'; opt.headers['X-VT'] = '1';
      opt.body = JSON.stringify(body);
    }
    return fetch(path, opt).then(function (res) {
      return res.json().catch(function () { return {}; }).then(function (data) {
        if (!res.ok) { var e = new Error(data.error || ('The server answered ' + res.status + '.')); e.status = res.status; throw e; }
        return data;
      });
    });
  }
  function fail(e) {
    if (e.status === 401) { login(); return; }
    S.status = e.message; S.statusKind = 'bad';
    var box = document.getElementById('status'); if (box) { box.textContent = e.message; box.className = 'status bad'; }
    else show(h('div', { class: 'note bad', text: e.message }), h('button', { text: 'Back to the overview', onclick: home }));
  }

  // ------------------------------------------------------------ term highlighting (a neutral reading aid)
  function buildMarks() {
    var t = (S.cfg && S.cfg.terms) || {};
    try {
      if (t.structure && t.metaheuristic) S.marks = new RegExp('(' + t.structure + ')|(' + t.metaheuristic + ')', 'gi');
    } catch (e) { S.marks = null; }
  }
  function marked(text) {
    var frag = document.createDocumentFragment(), last = 0, m;
    if (!S.marks || !text) { frag.appendChild(document.createTextNode(text || '')); return frag; }
    S.marks.lastIndex = 0;
    while ((m = S.marks.exec(text)) !== null) {
      if (m[0] === '') { S.marks.lastIndex++; continue; }
      frag.appendChild(document.createTextNode(text.slice(last, m.index)));
      frag.appendChild(h('mark', { class: m[1] ? 's' : 'm', text: m[0] }));
      last = m.index + m[0].length;
    }
    frag.appendChild(document.createTextNode(text.slice(last)));
    return frag;
  }

  // ------------------------------------------------------------ answers
  function blank() {
    return { include: '', exclusion_reason: '', category: '', primary_role: '', secondary_roles: [], mechanism: [],
             notes: '', cannot_decide: false };
  }
  function list(v) {
    if (Array.isArray(v)) return v.slice();
    return String(v || '').split(';').map(function (x) { return x.trim(); }).filter(Boolean);
  }
  function fromStored(a) {
    var out = blank(); if (!a) return out;
    out.include = a.include || ''; out.exclusion_reason = a.exclusion_reason || ''; out.category = a.category || '';
    out.primary_role = a.primary_role || ''; out.secondary_roles = list(a.secondary_roles);
    out.mechanism = list(a.mechanism); out.notes = a.notes || ''; out.cannot_decide = !!a.cannot_decide;
    return out;
  }
  function describe(a) {
    var box = h('div', { class: 'answer' });
    if (!a) { add(box, h('span', { class: 'muted', text: 'No answer.' })); return box; }
    if (a.include === 'no') {
      add(box, [h('b', { text: 'Exclude' }), ' · ' + (a.exclusion_reason || '?') + ' ' + (S.cfg.reasons[a.exclusion_reason] || '')]);
    } else if (a.include === 'yes') {
      var sec = list(a.secondary_roles), mech = list(a.mechanism);
      add(box, [h('b', { text: 'Include' }), ' · ' + (a.category || 'no category') + ' · ' + (a.primary_role || 'no role') +
        (sec.length ? ' (also ' + sec.join(', ') + ')' : '') + (mech.length ? ' · mechanism ' + mech.join(', ') : '')]);
    } else add(box, h('b', { text: 'No decision' }));
    if (a.cannot_decide) add(box, h('div', { class: 'small muted', text: 'Marked: the abstract does not allow a decision.' }));
    if (a.notes) add(box, h('div', { class: 'small', text: 'Notes: ' + a.notes }));
    if (a.note) add(box, h('div', { class: 'small', text: 'Reason given: ' + a.note }));
    return box;
  }
  function complete(a) {
    var judge = S.batch === 'adjudicate' || S.batch === 'confirm';
    if (a.include === 'no') return a.exclusion_reason ? '' : 'Choose the reason for the exclusion.';
    if (a.include === 'yes') {
      if (!a.category) return 'Choose the category.';
      if (!a.primary_role && !a.cannot_decide && !judge) return 'Choose the primary role.';
      return '';
    }
    return a.cannot_decide && !judge ? '' : 'Answer the first question: include or not.';
  }

  // ------------------------------------------------------------ sign in
  function login(message) {
    S.me = null;
    api('/api/users').then(function (data) {
      var who = h('select', { id: 'who' }, data.users.map(function (u) { return h('option', { value: u.id, text: u.name }); }));
      var pass = h('input', { type: 'password', id: 'pass', autocomplete: 'current-password' });
      var note = h('div', { class: 'note bad', text: message || '' });
      if (!message) note.hidden = true;
      function go() {
        api('/api/login', { user: who.value, passphrase: pass.value }).then(start).catch(function (e) {
          note.hidden = false; note.textContent = e.message; pass.value = ''; pass.focus();
        });
      }
      pass.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') go(); });
      show(h('h1', { text: 'Validation of the survey corpus' }),
        h('div', { class: 'card' }, note, h('label', { for: 'who', text: 'User' }), who,
          h('label', { for: 'pass', text: 'Passphrase' }), pass,
          h('p', null, h('button', { class: 'primary', text: 'Sign in', onclick: go }))));
      pass.focus();
    }).catch(function (e) { show(h('div', { class: 'note bad', text: e.message })); });
  }
  function logout() { api('/api/logout', {}).then(function () { login(); }, function () { login(); }); }

  // ------------------------------------------------------------ overview
  function topbar(title) {
    return h('div', { class: 'row spread' }, h('h1', { text: title }),
      h('div', { class: 'row small muted' }, S.me ? S.me.name : '', h('button', { text: 'Sign out', onclick: logout })));
  }
  function stepCard(n, batch, st, text) {
    var info = STEP[batch], card = h('div', { class: 'card' }), line, pct;
    add(card, h('h2', { text: n + '. ' + info.short }));
    add(card, h('p', { class: 'muted small', text: text }));
    if (!st.open) {
      add(card, h('p', { class: 'small', text: st.submitted ? 'Submitted ' + st.submitted + '.' : st.why }));
      return card;
    }
    pct = st.total ? Math.round(100 * st.done / st.total) : 100;
    line = h('div', { class: 'row' }, h('div', { class: 'bar grow' }, h('i')), h('span', { class: 'small', text: st.done + ' of ' + st.total }));
    line.querySelector('i').style.width = pct + '%';
    add(card, line);
    if (st.submitted) {
      add(card, h('div', { class: 'row' }, h('span', { class: 'note ok', text: 'Submitted ' + st.submitted + '. The answers are locked.' }),
        st.total ? h('button', { text: 'Look through', onclick: function () { work(batch, 0); } }) : null));
      return card;
    }
    var submit = h('button', { text: 'Submit', disabled: st.done < st.total });
    submit.addEventListener('click', function () {
      if (S.armed !== batch) {
        S.armed = batch; submit.textContent = 'Click again to submit. It cannot be undone.'; submit.className = 'danger';
        return;
      }
      S.armed = null;
      api('/api/submit', { batch: batch }).then(home).catch(fail);
    });
    add(card, h('div', { class: 'row' },
      st.total ? h('button', { class: 'primary', text: st.done ? (st.done < st.total ? 'Continue' : 'Look through') : 'Start',
        onclick: function () { work(batch, st.done < st.total ? -1 : 0); } }) : null, submit));
    return card;
  }
  function home() {
    S.batch = null; S.item = null; S.armed = null; S.returnTo = null;
    api('/api/me').then(function (me) {
      S.me = me; S.cfg = me.config; buildMarks();
      var kids = [topbar('Validation of the survey corpus'), h('div', { id: 'status', class: 'status' })];
      if (me.user === 'A' || me.user === 'B') {
        kids.push(stepCard(1, 'blind', me.steps.blind,
          'You see the title and the abstract only. No label is shown, and nothing about the label is sent to this page.'));
        kids.push(stepCard(2, 'reveal', me.steps.reveal, me.reveal_mode === 'after_submit'
          ? 'After you submit step 1, the records on which your answer differs from the label under test are shown with that label and its reason. You keep or change your answer; the blind answer stays as it was.'
          : 'After each locked answer that differs from the label under test, the label and its reason are shown. You keep or change your answer; the blind answer stays as it was.'));
        kids.push(stepCard(3, 'review', me.steps.review,
          'The records the assistant marked as unsure, with its label shown from the start. Confirm or correct.'));
      } else if (me.user === 'C') {
        kids.push(stepCard(1, 'adjudicate', me.steps.adjudicate,
          'The records on which the two blind codings differ. You see both answers and not the label under test.'));
        kids.push(stepCard(2, 'confirm', me.steps.confirm,
          'Flagged records whose label a reviewer changed. You see the earlier label and the reviewer\'s answer.'));
      } else kids.push(adminView(me));
      kids.push(h('p', null, h('button', { text: 'Codebook', onclick: function () { S.book = !S.book; home(); } })));
      if (S.book) kids.push(h('div', { class: 'card' }, h('pre', { class: 'book', text: S.cfg.text })));
      show.apply(null, kids);
    }).catch(function (e) { if (e.status === 401) login(); else fail(e); });
  }
  function adminView(me) {
    var rows = [], names = { blind: 'blind coding', reveal: 'comparison with the labels', review: 'flagged records',
                              adjudicate: 'adjudication', confirm: 'confirmation' };
    function line(who, batch, st) {
      rows.push(h('tr', null, h('td', { text: who }), h('td', { text: names[batch] }),
        h('td', { text: st.open ? st.done + ' of ' + st.total : 'not open yet' }), h('td', { text: st.submitted || '' })));
    }
    ['A', 'B'].forEach(function (c) { ['blind', 'reveal', 'review'].forEach(function (b) { line(me.coders[c].name, b, me.coders[c].steps[b]); }); });
    ['adjudicate', 'confirm'].forEach(function (b) { line(me.adjudicator.name, b, me.adjudicator.steps[b]); });
    var button = h('button', { class: 'primary', text: 'Download the results (zip)', disabled: !me.export_ready });
    button.addEventListener('click', function () {
      fetch('/api/export', { credentials: 'same-origin' }).then(function (res) {
        if (!res.ok) return res.json().then(function (d) { throw new Error(d.error || 'The export failed.'); });
        return res.blob().then(function (blob) {
          var a = h('a', { href: URL.createObjectURL(blob), download: 'validation_export.zip' });
          document.body.appendChild(a); a.click(); a.remove();
        });
      }).catch(fail);
    });
    return h('div', { class: 'card' }, h('h2', { text: 'Progress' }),
      h('table', null, h('tr', null, h('th', { text: 'Who' }), h('th', { text: 'Step' }), h('th', { text: 'Answered' }), h('th', { text: 'Submitted' })), rows),
      h('p', { class: 'small muted', text: me.export_ready ? 'The export can be repeated at any time; it always holds the current state.'
        : 'The export opens when both coders have submitted the blind coding, so that nobody can read the other coder\'s answers before.' }),
      h('p', null, button));
  }

  // ------------------------------------------------------------ one record
  function work(batch, index, recordKey) {
    S.batch = batch;
    var q = '/api/item?batch=' + encodeURIComponent(batch) +
      (recordKey ? '&key=' + encodeURIComponent(recordKey) : '&i=' + (index === undefined ? -1 : index));
    api(q).then(function (item) {
      S.item = item; S.dirty = false; S.opened = false;
      if (!item.record) { finished(item); return; }
      if (item.answer) S.ans = fromStored(item.answer);
      else if (batch === 'reveal') S.ans = fromStored(item.blind);
      else if (batch === 'review') { S.ans = fromStored(item.suggestion); S.ans.notes = ''; }
      else S.ans = blank();
      S.status = item.answer ? 'Saved' : (batch === 'review' ? 'Starts from the label' : '');
      S.statusKind = item.answer ? 'ok' : '';
      draw();
      window.scrollTo(0, 0);
    }).catch(fail);
  }
  function finished(item) {
    var back = S.returnTo; S.returnTo = null;
    if (back) { work(back.batch, back.index); return; }
    show(topbar(STEP[S.batch].title),
      h('div', { class: 'card' }, h('p', { text: item.total ? 'Every record in this step has an answer (' + item.done + ' of ' + item.total + ').'
        : 'There is no record in this step.' }),
        h('p', { class: 'muted small', text: item.closed ? 'This step has been submitted.' : 'Submit the step from the overview when you are satisfied with the answers.' }),
        h('p', null, h('button', { class: 'primary', text: 'Back to the overview', onclick: home }))));
  }

  function chip(label, on, hotkey, onclick, sub) {
    return h('button', { class: 'chip' + (on ? ' on' : ''), type: 'button', onclick: onclick, 'aria-pressed': on ? 'true' : 'false' },
      label, hotkey ? key(hotkey) : null, sub ? h('span', { class: 'sub', text: sub }) : null);
  }
  function set(field, value) {
    if (S.item.locked) return;
    var a = S.ans;
    if (field === 'include') {
      a.include = a.include === value ? '' : value;
      if (a.include !== 'no') a.exclusion_reason = '';
      if (a.include !== 'yes') { a.category = ''; a.primary_role = ''; a.secondary_roles = []; a.mechanism = []; }
    } else if (field === 'secondary_roles' || field === 'mechanism') {
      var at = a[field].indexOf(value);
      if (at >= 0) a[field].splice(at, 1); else a[field].push(value);
    } else if (field === 'cannot_decide') a.cannot_decide = !a.cannot_decide;
    else a[field] = a[field] === value ? '' : value;
    if (field === 'primary_role') a.secondary_roles = a.secondary_roles.filter(function (r) { return r !== a.primary_role; });
    if (a.primary_role !== 'R3' && a.secondary_roles.indexOf('R3') < 0) a.mechanism = [];
    S.dirty = true; S.status = 'Not saved'; S.statusKind = 'warn';
    draw();
  }
  function take(source) {
    if (S.item.locked || !source) return;
    var notes = S.ans.notes;
    S.ans = fromStored(source); S.ans.notes = notes;
    if (S.batch === 'adjudicate' || S.batch === 'confirm') S.ans.cannot_decide = false;
    S.dirty = true; S.status = 'Not saved'; S.statusKind = 'warn';
    draw();
  }

  function context() {
    var it = S.item, b = S.batch;
    if (b === 'blind') return it.locked ? h('div', { class: 'note info', text: 'This answer is locked.' }) : null;
    if (b === 'reveal') {
      return h('div', { class: 'cols' },
        h('div', { class: 'card' }, h('h2', { text: 'Your blind answer' }), describe(it.blind),
          h('p', null, h('button', { text: 'Keep my answer', onclick: function () { take(it.blind); } }, key('K')))),
        h('div', { class: 'card' }, h('h2', { text: it.suggestion.basis === 'human' ? 'Label under test (set by the authors)' : 'Label under test (AI assistant)' }),
          describe(it.suggestion), it.suggestion.sure === 'no' ? h('p', { class: 'small muted', text: 'The assistant marked this record as unsure.' }) : null,
          h('p', null, h('button', { text: 'Take this label', onclick: function () { take(it.suggestion); } }, key('L')))));
    }
    if (b === 'review') {
      return h('div', { class: 'card' }, h('h2', { text: 'Label of the AI assistant (marked as unsure)' }), describe(it.suggestion),
        h('p', { class: 'small muted', text: 'The form below starts from this label. Enter confirms it; change it where the abstract says otherwise.' }),
        h('p', null, h('button', { text: 'Reset to this label', onclick: function () { take(it.suggestion); } }, key('L'))));
    }
    var cards = [];
    if (b === 'confirm') cards.push(h('div', { class: 'card' }, h('h2', { text: 'Earlier label (AI assistant)' }), describe(it.suggestion),
      h('p', null, h('button', { text: 'Take this label', onclick: function () { take(it.suggestion); } }, key('L')))));
    (it.codings || []).forEach(function (c, i) {
      var hot = b === 'confirm' ? 'V' : (i === 0 ? 'A' : 'B');
      cards.push(h('div', { class: 'card' }, h('h2', { text: c.who }), describe(c.answer),
        h('p', null, h('button', { text: 'Take this answer', disabled: !c.answer || !c.answer.include,
          onclick: function () { take(c.answer); } }, key(hot)))));
    });
    return h('div', { class: 'cols' }, cards);
  }

  function form() {
    var a = S.ans, cfg = S.cfg, judge = S.batch === 'adjudicate' || S.batch === 'confirm', box = h('div', { class: 'card' });
    add(box, h('div', { class: 'q', text: '1. Is the record included?' }));
    add(box, h('div', { class: 'chips' },
      chip('Yes', a.include === 'yes', 'Y', function () { set('include', 'yes'); }),
      chip('No', a.include === 'no', 'N', function () { set('include', 'no'); }),
      judge ? null : chip('The abstract does not allow a decision', a.cannot_decide, 'U', function () { set('cannot_decide'); })));
    if (a.include === 'no') {
      add(box, h('div', { class: 'q', text: '2. Why not? When several reasons apply: E4, then E1, E2, E3.' }));
      add(box, h('div', { class: 'stack' }, Object.keys(cfg.reasons).map(function (code, i) {
        return chip(code + '  ' + cfg.reasons[code], a.exclusion_reason === code, String(i + 1), function () { set('exclusion_reason', code); });
      })));
    }
    if (a.include === 'yes') {
      add(box, h('div', { class: 'q', text: '2. Primary role. Ask the questions in this order; the first yes decides.' }));
      var hot = ['Q', 'W', 'E', 'R'];
      add(box, h('div', { class: 'stack' }, cfg.role_questions.map(function (rq, i) {
        return chip(rq.role + '  ' + (cfg.role_names[rq.role] || ''), a.primary_role === rq.role, hot[i], function () { set('primary_role', rq.role); }, rq.question);
      })));
      add(box, h('div', { class: 'q', text: '3. Category' }));
      add(box, h('div', { class: 'chips' }, cfg.categories.map(function (c, i) {
        return chip(c, a.category === c, String(i + 1), function () { set('category', c); });
      })));
      var usual = cfg.category_roles[a.category];
      if (usual && a.primary_role && usual.indexOf(a.primary_role) < 0) {
        add(box, h('div', { class: 'note warn', text: 'The codebook pairs "' + a.category + '" with ' + usual.join(' or ') + '. Keep your answer if the abstract supports it.' }));
      }
      add(box, h('div', { class: 'q', text: '4. Further roles (optional)' }));
      add(box, h('div', { class: 'chips' }, cfg.roles.filter(function (r) { return r !== a.primary_role; }).map(function (r) {
        return chip(r, a.secondary_roles.indexOf(r) >= 0, null, function () { set('secondary_roles', r); });
      })));
      if (a.primary_role === 'R3' || a.secondary_roles.indexOf('R3') >= 0) {
        add(box, h('div', { class: 'q', text: '5. Mechanism named in the abstract (role R3; several allowed, none if the abstract names none)' }));
        add(box, h('div', { class: 'chips' }, cfg.mechanisms.map(function (m) {
          return chip(m + '  ' + (cfg.mechanism_names[m] || ''), a.mechanism.indexOf(m) >= 0, null, function () { set('mechanism', m); });
        })));
      }
    }
    var notes = h('input', { type: 'text', id: 'notes', value: a.notes, maxlength: '2000', placeholder: 'Optional note' });
    notes.addEventListener('input', function () {
      a.notes = notes.value; S.dirty = true;
      var st = document.getElementById('status'); if (st) { st.textContent = 'Not saved'; st.className = 'status warn'; }
    });
    notes.disabled = !!S.item.locked;
    add(box, [h('label', { for: 'notes', text: 'Notes' }), notes]);
    return box;
  }

  function draw() {
    var it = S.item, r = it.record, info = STEP[S.batch], pct = it.total ? Math.round(100 * it.done / it.total) : 0;
    var bar = h('div', { class: 'bar grow' }, h('i')); bar.firstChild.style.width = pct + '%';
    var doi = r.doi ? h('a', { href: 'https://doi.org/' + r.doi, target: '_blank', rel: 'noopener noreferrer', text: 'Open the publication' }) : null;
    if (doi) doi.addEventListener('click', function () {
      S.opened = true; api('/api/opened', { batch: S.batch, key: r.key }).catch(function () {});
    });
    var title = h('p', { class: 'title' }); title.appendChild(marked(r.title));
    var abstract = h('div', { class: 'abstract' });
    if (r.abstract) abstract.appendChild(marked(r.abstract));
    else add(abstract, h('span', { class: 'muted', text: 'No abstract is available for this record. Decide from the title, or mark that it does not allow a decision.' }));
    var keepFocus = document.activeElement && document.activeElement.id === 'notes';
    show(
      h('div', { class: 'row' }, h('button', { text: 'Overview', onclick: leave }), h('b', { text: info.short }), bar,
        h('span', { class: 'small', text: 'Record ' + (it.index + 1) + ' of ' + it.total + ' · ' + it.done + ' answered' }),
        h('span', { id: 'status', class: 'status ' + (S.statusKind || ''), text: S.status || '' })),
      h('div', { class: 'card' }, title,
        h('p', { class: 'small muted' }, [r.year, r.venue].filter(Boolean).join(' · '), doi ? ' · ' : null, doi), abstract),
      context(), form(),
      h('div', { class: 'row spread' },
        h('button', { text: 'Back', disabled: it.index === 0, onclick: function () { go(-1); } }, key('←')),
        h('button', { text: 'Codebook', onclick: function () { S.book = !S.book; draw(); } }, key('?')),
        it.locked ? h('button', { class: 'primary', text: 'Next', onclick: function () { go(1); } }, key('Enter'))
          : h('button', { class: 'primary', text: 'Save and next', onclick: save }, key('Enter'))),
      S.book ? h('div', { class: 'card' }, h('pre', { class: 'book', text: S.cfg.text })) : null);
    if (keepFocus) { var n = document.getElementById('notes'); if (n) { n.focus(); n.setSelectionRange(n.value.length, n.value.length); } }
  }
  function leave() { S.book = false; home(); }
  function go(step) {
    var back = S.returnTo;
    if (back && step > 0) { S.returnTo = null; work(back.batch, back.index); return; }
    work(S.batch, Math.max(0, S.item.index + step));
  }
  function save() {
    var it = S.item, problem = complete(S.ans);
    if (it.locked) { go(1); return; }
    if (problem) { S.status = problem; S.statusKind = 'bad'; draw(); return; }
    var batch = S.batch, index = it.index, recordKey = it.record.key;
    api('/api/save', { batch: batch, key: recordKey, answer: S.ans, opened_doi: S.opened }).then(function (res) {
      if (batch === 'blind' && res.reveal) { S.returnTo = { batch: 'blind', index: index + 1 }; work('reveal', undefined, recordKey); return; }
      if (S.returnTo) { var back = S.returnTo; S.returnTo = null; work(back.batch, back.index); return; }
      work(batch, index + 1);
    }).catch(fail);
  }

  // ------------------------------------------------------------ keyboard
  document.addEventListener('keydown', function (ev) {
    if (!S.item || !S.item.record || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var inField = ev.target && (ev.target.tagName === 'INPUT' || ev.target.tagName === 'SELECT' || ev.target.tagName === 'TEXTAREA');
    if (ev.key === 'Enter') { if (ev.target && ev.target.tagName === 'BUTTON') return; ev.preventDefault(); save(); return; }
    if (ev.key === 'Escape' && inField) { ev.target.blur(); return; }
    if (inField) return;
    var k = ev.key.toLowerCase(), a = S.ans, cfg = S.cfg, it = S.item, n;
    if (k === 'arrowleft') { if (it.index > 0) go(-1); return; }
    if (k === '?') { S.book = !S.book; draw(); return; }
    if (it.locked) return;
    if (k === 'y') set('include', 'yes');
    else if (k === 'n') set('include', 'no');
    else if (k === 'u' && S.batch !== 'adjudicate' && S.batch !== 'confirm') set('cannot_decide');
    else if (k >= '1' && k <= '9') {
      n = Number(k) - 1;
      if (a.include === 'no' && n < Object.keys(cfg.reasons).length) set('exclusion_reason', Object.keys(cfg.reasons)[n]);
      else if (a.include === 'yes' && n < cfg.categories.length) set('category', cfg.categories[n]);
    } else if ('qwer'.indexOf(k) >= 0 && k.length === 1 && a.include === 'yes') {
      n = 'qwer'.indexOf(k); if (cfg.role_questions[n]) set('primary_role', cfg.role_questions[n].role);
    } else if (k === 'k' && S.batch === 'reveal') take(it.blind);
    else if (k === 'l' && it.suggestion) take(it.suggestion);
    else if (k === 'a' && S.batch === 'adjudicate' && it.codings[0]) take(it.codings[0].answer);
    else if (k === 'b' && S.batch === 'adjudicate' && it.codings[1]) take(it.codings[1].answer);
    else if (k === 'v' && S.batch === 'confirm' && it.codings[0]) take(it.codings[0].answer);
    else return;
    ev.preventDefault();
  });
  window.addEventListener('beforeunload', function (ev) { if (S.dirty && S.item && S.item.record && !S.item.locked) { ev.preventDefault(); ev.returnValue = ''; } });

  function start() { home(); }
  start();
})();
