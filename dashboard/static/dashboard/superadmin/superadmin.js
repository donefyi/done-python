

// ==========================================
// ACCESS & PERMISSIONS
// ==========================================

let permissionRows = [];
let permissionCanEdit = false;

(function registerTaskActivityListeners() {

    const events = [
        'mousemove',
        'mousedown',
        'keydown',
        'scroll',
        'touchstart',
        'click'
    ];

    events.forEach(function (eventName) {

        document.addEventListener(
            eventName,
            resetTaskIdleTimeout,
            { passive: true }
        );

    });

})();


// Get CSRF token
function getPermissionCsrfToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');

    for (let cookie of cookies) {
        cookie = cookie.trim();

        if (cookie.startsWith(name + '=')) {
            return decodeURIComponent(cookie.substring(name.length + 1));
        }
    }

    return '';
}


// Escape HTML
function escapePermissionHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, function(char) {
        return {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        }[char];
    });
}


// Load permissions from Django
async function loadPermissions() {

    const tbody = document.getElementById('perm-matrix-body');

    if (!tbody) return;

    tbody.innerHTML = `
        <tr>
            <td colspan="4" style="text-align:center;padding:25px;">
                Loading permissions...
            </td>
        </tr>
    `;

    try {

        const response = await fetch('/teamaccounts/api/permissions/', {
            method: 'GET',
            credentials: 'same-origin'
        });

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to load permissions.');
        }

        permissionRows = data.permissions || [];
        permissionCanEdit = data.can_edit === true;

        renderPermissionMatrix();

    } catch (error) {

        tbody.innerHTML = `
            <tr>
                <td colspan="4"
                    style="text-align:center;padding:25px;color:#dc3545;">
                    ${escapePermissionHTML(error.message)}
                </td>
            </tr>
        `;
    }
}


// Render permission matrix
function renderPermissionMatrix() {

    const tbody = document.getElementById('perm-matrix-body');
    const saveArea = document.getElementById('perm-save-area');

    if (!tbody) return;

    if (!permissionRows.length) {
        tbody.innerHTML = `
            <tr>
                <td colspan="4" style="text-align:center;padding:25px;">
                    No permissions found.
                </td>
            </tr>
        `;
        return;
    }

    let html = '';
    let currentCategory = '';

    permissionRows.forEach(function(permission) {

        const category = escapePermissionHTML(permission.category);

        // Category heading
        if (currentCategory !== permission.category) {

            currentCategory = permission.category;

            html += `
                <tr class="matrix-cat-hdr">
                    <td colspan="4">${category}</td>
                </tr>
            `;
        }

        const key = escapePermissionHTML(permission.permission_key);
        const label = escapePermissionHTML(permission.label);

        const superAdmin = permission.super_admin;
        const admin = permission.admin;
        const developer = permission.developer;

        html += `
            <tr data-permission-key="${key}">

                <td class="area-cell">${label}</td>

                <td>
                    <span class="perm-chk on">✓</span>
                </td>

                <td>
                    <label class="perm-toggle">
                        <input
                            type="checkbox"
                            class="permission-checkbox"
                            data-key="${key}"
                            data-role="admin"
                            ${admin ? 'checked' : ''}
                            ${permissionCanEdit ? '' : 'disabled'}
                        >
                        <span class="perm-chk ${admin ? 'on' : 'off'}">
                            ${admin ? '✓' : ''}
                        </span>
                    </label>
                </td>

                <td>
                    <label class="perm-toggle">
                        <input
                            type="checkbox"
                            class="permission-checkbox"
                            data-key="${key}"
                            data-role="developer"
                            ${developer ? 'checked' : ''}
                            ${permissionCanEdit ? '' : 'disabled'}
                        >
                        <span class="perm-chk ${developer ? 'on' : 'off'}">
                            ${developer ? '✓' : ''}
                        </span>
                    </label>
                </td>

            </tr>
        `;
    });

    tbody.innerHTML = html;

    if (saveArea) {
        saveArea.style.display = permissionCanEdit ? 'block' : 'none';
    }

    // Update checkbox appearance when changed
    tbody.querySelectorAll('.permission-checkbox').forEach(function(checkbox) {

            checkbox.addEventListener('click', function(event) {
                event.stopPropagation();
            });

            checkbox.addEventListener('change', function() {

                const indicator = this.parentElement.querySelector('.perm-chk');

                if (this.checked) {
                    indicator.classList.remove('off');
                    indicator.classList.add('on');
                    indicator.textContent = '✓';
                } else {
                    indicator.classList.remove('on');
                    indicator.classList.add('off');
                    indicator.textContent = '';
                }

                const message = document.getElementById('perm-save-message');

                if (message) {
                    message.style.color = '#b7791f';
                    message.textContent = 'Unsaved changes';
                }
            });

        });
}


/// Save permissions
async function savePermissions() {

    if (!permissionCanEdit) {
        alert('Only Super Admin can edit permissions.');
        return;
    }

    const button = document.getElementById('perm-save-btn');
    const message = document.getElementById('perm-save-message');

    button.disabled = true;
    button.textContent = 'Saving...';
    message.textContent = '';

    try {

        const updates = permissionRows.map(permission => {

            const adminCheckbox = document.querySelector(
                `.permission-checkbox[data-key="${permission.permission_key}"][data-role="admin"]`
            );

            const developerCheckbox = document.querySelector(
                `.permission-checkbox[data-key="${permission.permission_key}"][data-role="developer"]`
            );

            if (!adminCheckbox || !developerCheckbox) {
                throw new Error(
                    `Checkbox missing for permission: ${permission.permission_key}`
                );
            }

            return {
                permission_key: permission.permission_key,
                admin: adminCheckbox.checked,
                developer: developerCheckbox.checked
            };
        });

        const response = await fetch('/teamaccounts/api/permissions/save/', {
            method: 'POST',
            credentials: 'same-origin',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getPermissionCsrfToken()
            },
            body: JSON.stringify({
                permissions: updates
            })
        });

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to save permissions.');
        }

        message.style.color = '#198754';
        message.textContent = data.message;

        // Refresh permissions from database
        await loadPermissions();

    } catch (error) {

        console.error('Save permissions error:', error);

        message.style.color = '#dc3545';
        message.textContent = error.message;

    } finally {

        button.disabled = false;
        button.textContent = 'Save Changes';
    }
}


// ===== Team roster (simulates 35+ person scale) =====
// ===== Prospects & Funnel: data model (declared early — lesson learned from the TDZ bug) =====
const TEMP_CADENCE = {
  hot: '🔥 Hot Lead — you\'ll get a reminder to reach out every hour until this moves forward.',
  solid: '✅ Solid Lead — daily reminders to take the next step.',
  average: '🕐 Average Lead — a weekly nudge to stay in touch.'
};
// ===== Offer Templates: library of every offer ever sent (declared early, before any bare call needs it) =====
let offerCounter = 1043;
// ===== Billing & Payments: per-account history, now lives on Account List =====
const PAYMENT_HISTORY = {
  'Orange Hospitality': [
    { inv:'4456100711', date:'13 Aug 2026', amount:'$3,552', method:'Visa •••• 4242', received:'13 Aug 2026', status:'Paid' },
    { inv:'4456099204', date:'13 Jul 2026', amount:'$3,552', method:'Visa •••• 4242', received:'14 Jul 2026', status:'Paid' },
    { inv:'4456098012', date:'13 Jun 2026', amount:'$3,552', method:'Visa •••• 4242', received:'—', status:'Overdue' }
  ],
  'The Maine': [
    { inv:'4456100502', date:'01 Aug 2026', amount:'$4,445', method:'Mastercard •••• 8810', received:'01 Aug 2026', status:'Paid' },
    { inv:'4456099103', date:'01 Jul 2026', amount:'$4,445', method:'Mastercard •••• 8810', received:'02 Jul 2026', status:'Paid' }
  ],
  'Hospitality Academy by Done!': [
    { inv:'4456100305', date:'05 Aug 2026', amount:'$5,995', method:'Visa •••• 1187', received:'05 Aug 2026', status:'Paid' }
  ],
  'JA The Resort & Hotels': [],
  'Free Trial': []
};

const OFFERS_LIBRARY = [
  { num:'OFR-1042', company:'Orange Hospitality', date:'20 Jul 2026', amount:'$73,578', status:'Accepted', validUntil:'03 Aug 2026',
    draft:{ offerNum:'OFR-1042', date:'20 Jul 2026', company:'Orange Hospitality', contactName:'Orange Hospitality Team', contactFirstName:'there', owner:'Samuel Graham', type:'platform', sectionTitle:'Your DONE Academy',
      openingText:"It was great connecting with you about Orange Hospitality. Based on what you've shared, we've put together something we think will genuinely move the needle for your team.",
      includeCredibility:true,
      programs:[{title:'Your DONE Academy', meta:'Annual', description:'Your own branded online academy — web, iOS, and Android — covering 4 brands and 6 locations, with orientation, job training, quizzes, and certification built in from day one.'},{title:'Integration — Ready to launch', meta:'One-time', description:'We handle the setup so your team is live and confident from the first week, not months in.'}],
      lines:[{label:'DONE Academy License — 4 brands/locations (Annual)', price:'$27,000'},{label:'Integration — Ready to launch', price:'$24,750'},{label:'Live Training — Management Development Program', price:'$21,828'}],
      total:'$73,578', paymentTerms:'50% due on confirmation, 50% due on completion. Invoiced in USD, payable by bank transfer.',
      cancellationTerms:'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer was valid for 14 days from the date above.' } },
  { num:'OFR-1039', company:'The Maine', date:'12 Jul 2026', amount:'$53,348', status:'Accepted', validUntil:'26 Jul 2026',
    draft:{ offerNum:'OFR-1039', date:'12 Jul 2026', company:'The Maine', contactName:'The Maine Team', contactFirstName:'there', owner:'Samuel Graham', type:'platform', sectionTitle:'Your DONE Academy',
      openingText:"Thank you for reaching out — it's clear The Maine is ready to invest in your people, and that's exactly the kind of partner we love working with.",
      includeCredibility:true,
      programs:[{title:'Your DONE Academy', meta:'Annual', description:'Your own branded online academy across 3 brands and 5 locations, with orientation, job training, quizzes, and certification built in from day one.'}],
      lines:[{label:'DONE Academy License — 3 brands/locations (Annual)', price:'$46,359'},{label:'Integration — Integration live', price:'$6,989'}],
      total:'$53,348', paymentTerms:'50% due on confirmation, 50% due on completion. Invoiced in USD, payable by bank transfer.',
      cancellationTerms:'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer was valid for 14 days from the date above.' } },
  { num:'OFR-1035', company:'JA The Resort & Hotels', date:'28 Jun 2026', amount:'$53,178', status:'Accepted', validUntil:'12 Jul 2026',
    draft:{ offerNum:'OFR-1035', date:'28 Jun 2026', company:'JA The Resort & Hotels', contactName:'JA The Resort & Hotels Team', contactFirstName:'there', owner:'Mark Dickinson', type:'platform', sectionTitle:'Your DONE Academy',
      openingText:"Following our conversation, I wanted to put together something tailored specifically to what JA The Resort & Hotels needs right now — not a generic package, the right mix for you.",
      includeCredibility:true,
      programs:[{title:'Your DONE Academy', meta:'Annual', description:'Your own branded online academy across 7 brands and 9 locations, with orientation, job training, quizzes, and certification built in from day one.'}],
      lines:[{label:'DONE Academy License — 7 brands/locations (Annual)', price:'$29,184'},{label:'Integration — Ready to launch', price:'$24,750'}],
      total:'$53,934', paymentTerms:'50% due on confirmation, 50% due on completion. Invoiced in USD, payable by bank transfer.',
      cancellationTerms:'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer was valid for 14 days from the date above.' } },
  { num:'OFR-1031', company:'Bianchi Ristorante Group', date:'10 Aug 2026', amount:'$41,200', status:'Pending', validUntil:'24 Aug 2026', prospectId:'p1',
    draft:{ offerNum:'OFR-1031', date:'10 Aug 2026', company:'Bianchi Ristorante Group', contactName:'Marco Bianchi', contactFirstName:'Marco', contactEmail:'marco@bianchiristorante.com', owner:'Samuel Graham', type:'training', sectionTitle:'Training Package — What You Get', prospectId:'p1',
      openingText:"Thank you for reaching out — it's clear Bianchi Ristorante Group is ready to invest in your people, and we've put together the right mix based on what you're looking for.",
      includeCredibility:true,
      programs:[{title:'Management Development Program', meta:'12 sessions × 4 hours · Current and aspiring managers', description:"Twelve sessions that turn a good shift-runner into a real leader people want to follow. Confident, high-performing managers who drive results."},{title:'Sell Like a Rockstar', meta:'1 day + 2 follow-ups · FOH staff and managers', description:"Teaches upselling that feels like hospitality, not pressure — most teams see check averages climb 10–30% while staying authentic."}],
      lines:[{label:'Management Development Program — 12 sessions × 4 hours', price:'$9,750'},{label:'Sell Like a Rockstar — 1 day + 2 follow-ups', price:'$2,950'},{label:'Meeting Management for Restaurant Managers — 4 hours', price:'$1,200'}],
      total:'$41,200', paymentTerms:'50% due on confirmation, 50% due on completion. Invoiced in USD, payable by bank transfer.',
      cancellationTerms:'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer is valid for 14 days from the date above.' } }
];

const PROSPECTS_STATE = {
  p1: { name:'Marco Bianchi', company:'Bianchi Ristorante Group', email:'marco@bianchiristorante.com', temp:'average', contacts:1,
        activity:[{ts:'12 Aug 2026, 09:15', by:'Samuel Graham', type:'system', text:'Lead created from website contact form.'}] },
  p2: { name:'Aisha Karim', company:'Nomad Hospitality', email:'aisha@nomadhospitality.com', temp:'average', contacts:1,
        activity:[{ts:'11 Aug 2026, 16:40', by:'Mark Dickinson', type:'system', text:'Found via cold outreach list, added manually.'}] },
  p3: { name:'Tom Reilly', company:"Reilly's Pub Co", email:'tom@reillyspub.com', temp:'hot', contacts:3,
        activity:[{ts:'13 Aug 2026, 10:02', by:'Samuel Graham', type:'system', text:'Referred by Karim Aziz using code KARIM10.'},
                   {ts:'13 Aug 2026, 11:15', by:'Samuel Graham', type:'call', text:'Very interested, wants a demo this week.'},
                   {ts:'13 Aug 2026, 15:40', by:'Samuel Graham', type:'email', subject:'DONE pricing for Reilly\'s Pub Co', text:'Sent over our pricing and a summary of what we discussed on the call.'}] },
  p4: { name:'Fatima Zayed', company:'Zayed F&B', email:'fatima@zayedfb.com', temp:'solid', contacts:2,
        activity:[{ts:'12 Aug 2026, 14:20', by:'Samuel Graham', type:'system', text:'Introduced by The LightUp Group.'},
                   {ts:'12 Aug 2026, 16:00', by:'Samuel Graham', type:'call', text:'Left voicemail, will try again Thursday.'}] },
  p5: { name:'Chen Wei', company:'Wei Dining Collective', email:'chen@weidining.com', temp:'solid', contacts:2,
        activity:[{ts:'10 Aug 2026, 11:30', by:'Mark Dickinson', type:'call', text:'Booked a demo for next Tuesday.'},
                   {ts:'10 Aug 2026, 11:35', by:'Mark Dickinson', type:'email', subject:'Your DONE demo — calendar invite', text:'Sent the calendar invite and a few prep questions ahead of the demo.'}] },
  p6: { name:'Sara Novak', company:'Novak Hotels', email:'sara@novakhotels.com', temp:'hot', contacts:4,
        activity:[{ts:'08 Aug 2026, 09:00', by:'Samuel Graham', type:'system', text:'Referred by Priya Suresh using code PRIYA25.'},
                   {ts:'08 Aug 2026, 09:30', by:'Samuel Graham', type:'system', text:'Started 7-day trial.'},
                   {ts:'09 Aug 2026, 10:00', by:'Samuel Graham', type:'call', text:'Checked in — loving the AI Course Builder.'},
                   {ts:'11 Aug 2026, 13:00', by:'Samuel Graham', type:'call', text:'Discussing which brands to onboard first.'}] },
  p7: { name:'Omar Fathi', company:'Fathi Restaurants', email:'omar@fathirestaurants.com', temp:'average', contacts:2,
        activity:[{ts:'05 Aug 2026, 13:15', by:'Samuel Graham', type:'system', text:'Started trial after a website signup.'},
                   {ts:'07 Aug 2026, 09:00', by:'Samuel Graham', type:'email', subject:'How\'s your trial going?', text:'Sent a check-in email, no reply yet.'}] },
  p8: { name:'Layal Haddad', company:'Haddad Hospitality', email:'layal@haddadhospitality.com', temp:'solid', contacts:5,
        activity:[{ts:'01 Aug 2026, 10:00', by:'Mark Dickinson', type:'system', text:'Converted — now a paying Account.'}] },
  p9: { name:'Priya Menon', company:'Menon Coastal Kitchens', email:'priya@menoncoastal.com', temp:'hot', contacts:1,
        activity:[{ts:'14 Aug 2026, 10:47', by:'System', type:'system', text:'Captured live from done.fyi/sign-up/ — reached Order Now but did not complete payment. Organization size: 11–50. Academy name: "Menon Coastal Kitchens Academy". Configured: 1 brand, 2 locations (1 Primary, 1 Other), billing cycle: Yearly. Cart total at checkout: $2,844/yr. Auto-tagged Hot — checkout-stage intent is the strongest signal we get.'}] }
};
// Global system-wide log of every email sent from a prospect's tag — feeds both the Sent Emails folder and each rep's personal Sent mailbox
const EMAILS_SENT = [
  { from:'Samuel Graham', fromEmail:'samuel@done.fyi', to:'Tom Reilly', toEmail:'tom@reillyspub.com', subject:"DONE pricing for Reilly's Pub Co", body:"Sent over our pricing and a summary of what we discussed on the call.", date:'13 Aug 2026, 15:40', prospectId:'p3' },
  { from:'Mark Dickinson', fromEmail:'mark@done.fyi', to:'Chen Wei', toEmail:'chen@weidining.com', subject:'Your DONE demo — calendar invite', body:'Sent the calendar invite and a few prep questions ahead of the demo.', date:'10 Aug 2026, 11:35', prospectId:'p5' },
  { from:'Samuel Graham', fromEmail:'samuel@done.fyi', to:'Omar Fathi', toEmail:'omar@fathirestaurants.com', subject:"How's your trial going?", body:'Sent a check-in email, no reply yet.', date:'07 Aug 2026, 09:00', prospectId:'p7' }
];

// ===== Training Library: DONE's Super Admin program repository — all 20 programs, hosted centrally =====
const PROGRAM_LIBRARY = [
  { id:'pr1', title:'Powering Forward', cat:'A', catLabel:'Morale Boosting', duration:'4-hour session', audience:'Entire team — FOH, BOH, supervisors, managers', topics:'Mindset elevation, personal acceleration stories, team energy recharge, 30-day commitments, celebration rituals', outcome:'Instant lift in attitude and momentum — ideal quarterly or post-expansion.', trainer:'Mark Dickinson', price:1200, free:false, space:'online', linkedPricing:false, blurb:"A jolt of energy your team can feel by lunchtime — perfect for a reset after a tough quarter or a big expansion." },
  { id:'pr2', title:'Inspiring Your Team', cat:'A', catLabel:'Morale Boosting', duration:'2-hour session', audience:'Intact teams — FOH, BOH, or mixed', topics:'Guest-experience challenges, mutual respect activities, recognition frameworks, "wow moment" brainstorming', outcome:'Deeper bonds, visible pride, immediate improvement in guest interactions.', trainer:'Mark Dickinson', price:0, free:true, space:'feed', linkedPricing:false, blurb:"Turns strangers who work together into a team that actually likes each other — and it shows in every guest interaction." },
  { id:'pr3', title:'Obsessed with Success', cat:'A', catLabel:'Morale Boosting', duration:'2–4 hours (flexible)', audience:'Full teams or departments', topics:'Group challenges, real-time application exercises, celebration of small wins', outcome:'A culture shift toward proactive, guest-first excellence.', trainer:'Mark Dickinson', price:1100, free:false, space:'online', linkedPricing:false, blurb:"Builds a team that chases 'wow' moments on their own, without being told to." },
  { id:'pr4', title:'Outstanding Guest Experiences Program', cat:'B', catLabel:'Performance Enhancement', duration:'12 × 2-hour modules', audience:'Waiters, hosts, bartenders, runners — anyone guest-facing', topics:'Greetings, body language, service sequences, personalization, complaint recovery, natural upselling', outcome:'Consistent 5-star service, higher loyalty, glowing reviews.', trainer:'Mark Dickinson', price:6750, free:false, space:'advanced', linkedPricing:false, blurb:"The full service journey, module by module, until 5-star becomes the default, not the exception." },
  { id:'pr5', title:'Sell Like a Rockstar', cat:'B', catLabel:'Performance Enhancement', duration:'1 full day + two 2-hour follow-ups', audience:'FOH staff and managers', topics:'Menu mastery, reading guests, suggestive selling, objection handling, bundling, closing without pressure', outcome:'10–30% average check increase while staying authentic.', trainer:'Mark Dickinson', price:2950, free:false, space:'online', linkedPricing:false, blurb:"Teaches upselling that feels like hospitality, not pressure — most teams see check averages climb 10–30%." },
  { id:'pr6', title:'Building an Ultimate Sequence of Service', cat:'B', catLabel:'Performance Enhancement', duration:'1 full day', audience:'Managers and supervisors', topics:'Sequence design & documentation, custom checklists, observation frameworks, coaching techniques', outcome:'Standardized, repeatable service across all locations and shifts.', trainer:'Mark Dickinson', price:2200, free:false, space:'advanced', linkedPricing:false, blurb:"Gives managers a documented, coachable standard instead of 'just watch and learn.'" },
  { id:'pr7', title:'70×7 — Mastering Restaurant Management', cat:'B', catLabel:'Performance Enhancement', duration:'3 consecutive days', audience:'Managers and key leaders', topics:'Strategy, product, marketing, people, numbers, processes, customers — 7 pillars', outcome:'Seven major operational breakthroughs across the whole business.', trainer:'Mark Dickinson', price:4950, free:false, space:'advanced', linkedPricing:false, blurb:"Seven breakthrough conversations that rebuild how the whole business runs." },
  { id:'pr8', title:'Management Development Program', cat:'C', catLabel:'Management & Technical', duration:'12 sessions × 4 hours', audience:'Current and aspiring managers', topics:'Leadership fundamentals, team coaching, performance management, decision-making, conflict resolution', outcome:'Confident, high-performing managers who drive results.', trainer:'Mark Dickinson', price:9750, free:false, space:'advanced', linkedPricing:true, blurb:"Twelve sessions that turn a good shift-runner into a real leader people want to follow." },
  { id:'pr9', title:'Future Leaders Program — PRINCIPLES', cat:'C', catLabel:'Management & Technical', duration:'Modular — 20 principles', audience:'Emerging leaders, supervisors, assistant managers', topics:'Why Am I a Manager, My MAP, Change Management, Listening, Hospitality Relativity, Time Management, and 14 more', outcome:'Principled, strategic, ready-to-lead future executives.', trainer:'Mark Dickinson', price:6790, free:false, space:'advanced', linkedPricing:true, blurb:"Twenty principles that teach emerging leaders to think like owners, not just supervisors." },
  { id:'pr10', title:'Leadership for Future Leaders', cat:'C', catLabel:'Management & Technical', duration:'1 full day', audience:'Supervisors and assistant managers', topics:'Core leadership foundations, delegation practice, scenario-based learning', outcome:'Confident, capable supervisors.', trainer:'Mark Dickinson', price:1950, free:false, space:'online', linkedPricing:false, blurb:"One day to hand a frontline star the confidence to lead, not just supervise." },
  { id:'pr11', title:'Supervisory Skills — Micro Training Sessions', cat:'C', catLabel:'Management & Technical', duration:'5 × 1-hour micro-sessions', audience:'Future leaders and supervisors', topics:'See the Room, Problem Guest Handling, Listening & Taking Action, Outstanding Daily Briefings', outcome:'Stronger on-floor leadership.', trainer:'Mark Dickinson', price:950, free:false, space:'online', linkedPricing:false, blurb:"Five bite-sized sessions, each one solving a problem supervisors hit every single shift." },
  { id:'pr12', title:'Management Diagnostics', cat:'C', catLabel:'Management & Technical', duration:'4 hours', audience:'Managers', topics:'Diagnostic frameworks, checklists, case studies, rapid decision tools', outcome:'Faster problem-solving and prevention.', trainer:'Mark Dickinson', price:1200, free:false, space:'online', linkedPricing:false, blurb:"Teaches managers to spot what's actually wrong before it becomes a bad review." },
  { id:'pr13', title:'Train the Trainer', cat:'C', catLabel:'Management & Technical', duration:'3 full consecutive days', audience:'Internal trainers and managers', topics:'Adult learning principles, session design, facilitation skills, evaluation techniques — certified', outcome:'Self-sustaining in-house training capability.', trainer:'Mark Dickinson', price:4950, free:false, space:'advanced', linkedPricing:true, blurb:"Builds your own in-house trainers, so great training doesn't leave when someone does." },
  { id:'pr14', title:'Speaking in Public', cat:'C', catLabel:'Management & Technical', duration:'3 full consecutive days', audience:'Managers, trainers, leaders', topics:'Structure, voice & body language, storytelling, handling nerves, virtual delivery — certified', outcome:'Confident, inspiring communicators.', trainer:'Mark Dickinson', price:4950, free:false, space:'advanced', linkedPricing:false, blurb:"For anyone who freezes up in front of a team — three days later, they don't." },
  { id:'pr15', title:'Developing Live Training', cat:'C', catLabel:'Management & Technical', duration:'4 hours', audience:'Managers creating internal live sessions', topics:'Session design templates, engagement techniques, delivery tips', outcome:'More effective in-house training.', trainer:'Mark Dickinson', price:1200, free:false, space:'online', linkedPricing:false, blurb:"Everything a manager needs to build training sessions people actually stay awake for." },
  { id:'pr16', title:'Powerful Conversations — Communication in Action', cat:'C', catLabel:'Management & Technical', duration:'2–4 hours (flexible)', audience:'Managers', topics:'Role-plays, feedback models, difficult conversation frameworks', outcome:'Clearer, more productive communication.', trainer:'Mark Dickinson', price:0, free:true, space:'feed', linkedPricing:false, blurb:"The difference between a manager who avoids hard conversations and one who has them well." },
  { id:'pr17', title:'Everything You Need to Know to Run a Restaurant', cat:'C', catLabel:'Management & Technical', duration:'16 × 1-hour sessions', audience:'Managers seeking complete operational mastery', topics:'Full 16-part comprehensive operations guide', outcome:'Total command of restaurant management.', trainer:'Mark Dickinson', price:8500, free:false, space:'advanced', linkedPricing:false, blurb:"Sixteen sessions, one complete operator — nothing left to guess at." },
  { id:'pr18', title:'Executive Coaching', cat:'C', catLabel:'Management & Technical', duration:'100-day program, 11 × 1-hour sessions', audience:'Senior managers only', topics:'Tailored strategic coaching, accountability, breakthrough planning', outcome:'Elevated leadership at the top.', trainer:'Mark Dickinson', price:12500, free:false, space:'advanced', linkedPricing:false, blurb:"One hundred days of one-on-one coaching for the leaders carrying the most weight." },
  { id:'pr19', title:'Meeting Management for Restaurant Managers', cat:'C', catLabel:'Management & Technical', duration:'4 hours', audience:'Managers and supervisors', topics:'Agenda templates, facilitation rules, time management, productive outcomes', outcome:'Efficient, focused, high-impact meetings.', trainer:'Mark Dickinson', price:1200, free:false, space:'online', linkedPricing:false, blurb:"Turns meetings people dread into meetings that actually move things forward." },
  { id:'pr20', title:'Reporting for Managers', cat:'C', catLabel:'Management & Technical', duration:'4 hours', audience:'Managers and supervisors', topics:'Outstanding report structures, meaningful KSIs, templates', outcome:'Clear visibility and smarter decisions.', trainer:'Mark Dickinson', price:1200, free:false, space:'online', linkedPricing:false, blurb:"Reports that tell a story instead of just listing numbers — and get read as a result." }
];

const TEAM_MEMBERS = [
  {name:'Mark Dickinson', initials:'MD', role:'General Manager · Super Admin'},
  {name:'Raj Chouhan', initials:'RC', role:'Head of Programmers · Super Admin'},
  {name:'Pragati Jogani', initials:'PJ', role:'Assistant Programmer · Admin'},
  {name:'Hiren Kevadiya', initials:'HK', role:'App Programmer · Developer'},
  {name:'Sean Demonstration', initials:'SD', role:'App Programmer · Developer'},
  {name:'Amelia Cross', initials:'AC', role:'App Programmer · Developer'},
  {name:'Noah Bennett', initials:'NB', role:'Assistant Programmer · Admin'},
  {name:'Layla Haddad', initials:'LH', role:'App Programmer · Developer'},
  {name:'Tomás Rivera', initials:'TR', role:'Assistant Programmer · Admin'},
  {name:'Priya Chandra', initials:'PC', role:'App Programmer · Developer'},
  {name:'Ethan Wallace', initials:'EW', role:'App Programmer · Developer'},
  {name:'Zara Ahmed', initials:'ZA', role:'Assistant Programmer · Admin'},
  {name:'Omar Saleh', initials:'OS', role:'App Programmer · Developer'},
  {name:'Grace Lin', initials:'GL', role:'App Programmer · Developer'}
];
const teamSearchState = {};

function initTeamSearch(id, mode, defaultNames, useRoster = false) {

    const isDynamicUsers = useRoster || Array.isArray(defaultNames) &&
        defaultNames.length > 0 &&
        typeof defaultNames[0] === 'object';

    teamSearchState[id] = {
        mode: mode,
        useRoster,
        users: isDynamicUsers ? defaultNames : [],
        selected: isDynamicUsers ? [] : (defaultNames || []).slice(),
        selectedIds: []
    };

    renderTeamChips(id);
}

function renderTeamChips(id) {
    const state = teamSearchState[id];
    const chipsEl = document.getElementById('ts-' + id + '-chips');

    if (!state || !chipsEl) return;

    const selections = state.useRoster
        ? state.selectedIds.map(userId => state.users.find(user => user.id === userId))
        : state.selected.map(name => ({ name }));

    chipsEl.innerHTML = selections.map(selection => {
        const { name } = selection;
        let member = state.useRoster
            ? selection
            : state.users.find(user => user.name === name);

        // Fallback for existing hardcoded team members
        if (!member) {
            member = TEAM_MEMBERS.find(x => x.name === name);
        }

        const initials = member ? member.initials : '?';

        const removeValue = state.useRoster
            ? selection.id
            : "'" + name.replace(/'/g, "\\'") + "'";
        const avatar = member && member.image
            ? `<img src="${tmEscape(member.image)}" class="meeting-avatar-img" alt="">`
            : `<div class="a">${tmEscape(initials)}</div>`;

        return `
            <div class="ts-chip">
                ${avatar}
                ${tmEscape(name)}
                <span class="rm"
                    onmousedown="removeTeamMember('${id}',${removeValue})">
                    ✕
                </span>
            </div>
        `;
    }).join('');
}
function filterTeamSearch(id) {

    // Use live API only for Create Item Assign To
    if (id === 'assignto') {
        searchSuperAdminUsers();
        return;
    }

    // Existing functionality for other dropdowns
    const state = teamSearchState[id];
    const input = document.getElementById('ts-' + id + '-input');

    if (!state || !input) return;

    const query = input.value.trim().toLowerCase();
    const dropdown = document.getElementById('ts-' + id + '-dropdown');

    const members = state.useRoster ? state.users : TEAM_MEMBERS;
    let results = members.filter(m =>
        m.name.toLowerCase().includes(query)
    );

    if (state.mode === 'multi') {
        results = state.useRoster
            ? results.filter(m => !state.selectedIds.includes(m.id))
            : results.filter(m => !state.selected.includes(m.name));
    }

    const capped = results.slice(0, 6);

    let html = capped.map(m => {
        const selectValue = state.useRoster
            ? m.id
            : "'" + m.name.replace(/'/g, "\\'") + "'";
        return `<div class="ts-option"
            onmousedown="selectTeamMember('${id}',${selectValue})">
            <div class="a">${tmEscape(m.initials)}</div>
            <div class="ts-option-main">
                <b>${tmEscape(m.name)}</b>
                ${m.role ? `<span>${tmEscape(m.role)}</span>` : ''}
            </div>
        </div>`;
    }).join('');

    if (results.length === 0) {
        html = `<div class="ts-empty-note">No one matches "${tmEscape(input.value)}"</div>`;
    }

    dropdown.innerHTML = html;
    dropdown.classList.add('open');
}

let teamSearchRequest = null;
let selectedAssigneeId = null;


let teamManagers = [];

async function loadTeamManagers(role) {

    const results = document.getElementById('ta-manager-results');
    const searchInput = document.getElementById('ta-manager-search');
    const hiddenInput = document.getElementById('ta-new-reports-to');

    searchInput.value = '';
    hiddenInput.value = '';
    results.innerHTML = '<div class="ta-manager-empty">Loading managers...</div>';
    results.style.display = 'block';

    try {
        const response = await fetch(
            `/teamaccounts/api/managers/?role=${encodeURIComponent(role)}`
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to load managers');
        }

        teamManagers = data.managers || [];

        renderTeamManagers(teamManagers);

    } catch (error) {
        console.error('Manager loading error:', error);
        results.innerHTML =
            '<div class="ta-manager-empty">Unable to load managers.</div>';
    }
}

function searchTeamManagers(value) {

    const search = value.trim().toLowerCase();

    const filtered = teamManagers.filter(manager =>
        (manager.name || '').toLowerCase().includes(search) ||
        (manager.email || '').toLowerCase().includes(search)
    );

    renderTeamManagers(filtered);
}

function renderTeamManagers(managers) {

    const results = document.getElementById('ta-manager-results');

    if (!managers.length) {
        results.innerHTML =
            '<div class="ta-manager-empty">No managers found.</div>';
        results.style.display = 'block';
        return;
    }

    results.innerHTML = managers.map(manager => `
        <div class="ta-manager-item"
             onclick="selectTeamManager(${manager.id})">
            <strong>${escapeHtml(manager.name)}</strong>
            <small>${escapeHtml(manager.email)}</small>
        </div>
    `).join('');

    results.style.display = 'block';
}

async function saveTeamMember() {

   
    const role = document.getElementById('ta-new-role').value;
    const first_name = document.getElementById('ta-first-name').value;
    const last_name = document.getElementById('ta-last-name').value;
    const email = document.getElementById('ta-email').value;
    const dob = document.getElementById('ta-dob').value;
    const reportsTo = document.getElementById('ta-new-reports-to').value;

    

    if (!role) {
        alert('Please select a role.');
        return;
    }

    if (!reportsTo) {
        alert('Please select Reports To.');
        return;
    }

    const payload = {
        role: role,
        reports_to: reportsTo,
        first_name:first_name,
        last_name:last_name,
        email:email,
        dob:dob
    };

    try {
        const response = await fetch('/teamaccounts/api/add/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCookie('csrftoken')
            },
            body: JSON.stringify(payload)
        });

        const data = await response.json();

        if (!response.ok || !data.status) {
            alert(data.message || 'Unable to add team member.');
            return;
        }

        alert(
            'Team member added successfully!\n\n' +
            'User ID: ' + data.user_id +
            '\nTemporary Password: ' + data.temporary_password
        );


        document.getElementById('modal-addmember').classList.remove('open');

        // Refresh Team Accounts table
        loadTeamAccounts();

        // Close your existing modal here.

    } catch (error) {
        console.error('Save team member error:', error);
        alert('Something went wrong while saving.');
    }
}

function selectTeamManager(id) {

    const manager = teamManagers.find(item => item.id == id);

    if (!manager) return;

    document.getElementById('ta-new-reports-to').value = manager.id;

    document.getElementById('ta-manager-search').value =
        manager.name + ' (' + manager.email + ')';

    document.getElementById('ta-manager-results').style.display = 'none';
}

function searchSuperAdminUsers() {

    const input = document.getElementById('ts-assignto-input');
    const dropdown = document.getElementById('ts-assignto-dropdown');

    if (!input || !dropdown) return;

    const query = input.value.trim();

    if (teamSearchRequest) {
        clearTimeout(teamSearchRequest);
    }

    if (query.length < 2) {
        dropdown.innerHTML = '';
        dropdown.classList.remove('open');
        return;
    }

    teamSearchRequest = setTimeout(function () {

        dropdown.innerHTML =
            '<div class="ts-empty-note">Searching...</div>';

        dropdown.classList.add('open');

        fetch('/taskmanager/api/team-members/?q=' + encodeURIComponent(query))
            .then(response => {
                if (!response.ok) {
                    throw new Error('API request failed');
                }
                return response.json();
            })
            .then(data => {

                // API returns results, not users
                if (!data.status || !Array.isArray(data.results)) {
                    throw new Error('Invalid API response');
                }

                if (input.value.trim() !== query) return;

                if (data.results.length === 0) {
                    dropdown.innerHTML =
                        '<div class="ts-empty-note">No Super Admin found</div>';
                    return;
                }

                dropdown.innerHTML = data.results.map(user => {

                    const initials = user.name
                        .split(' ')
                        .map(part => part.charAt(0))
                        .slice(0, 2)
                        .join('')
                        .toUpperCase();

                    return `
                        <div class="ts-option"
                             onmousedown="selectAssignee(${user.id}, '${encodeURIComponent(user.name)}')">

                            <div class="a">${initials}</div>

                            <div class="ts-option-main">
                                <b>${escapeTeamHTML(user.name)}</b>
                                <span>${escapeTeamHTML(user.email || '')}</span>
                            </div>

                        </div>
                    `;
                }).join('');

            })
            .catch(error => {

                console.error('Team search error:', error);

                dropdown.innerHTML =
                    '<div class="ts-empty-note">Unable to load team members</div>';
            });

    }, 250);
}
function escapeTeamHTML(value) {
    return String(value || '').replace(/[&<>"']/g, function(char) {
        return {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        }[char];
    });
}



let teamAccountsRequest = 0;

function getTeamInitials(name) {
    return String(name || '')
        .trim()
        .split(/\s+/)
        .filter(Boolean)
        .slice(0, 2)
        .map(part => part.charAt(0).toUpperCase())
        .join('') || '?';
}

async function loadTeamAccounts() {

    const requestNumber = ++teamAccountsRequest;

    const tbody = document.getElementById(
        'team-accounts-tbody'
    );

    if (!tbody) return;

    tbody.innerHTML = `
        <tr>
            <td colspan="7" class="text-center">
                Loading team members...
            </td>
        </tr>
    `;

    try {

        const response = await fetch(
            '/teamaccounts/api/list/',
            {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            }
        );

        if (!response.ok) {
            throw new Error(`HTTP error: ${response.status}`);
        }

        const data = await response.json();

        if (requestNumber !== teamAccountsRequest) return;

        if (!data.status) {
            throw new Error(
                data.message || 'Unable to load team accounts.'
            );
        }

        renderTeamAccountCounts(data.summary);
        renderTeamAccountsTable(data.team_members || []);

    } catch (error) {

        if (requestNumber !== teamAccountsRequest) return;

        console.error('Team Accounts API Error:', error);

        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center">
                    Unable to load team members.
                    Please try again.
                </td>
            </tr>
        `;
    }
}


// -----------------------------------------
// Render summary cards
// -----------------------------------------
function renderTeamAccountCounts(summary) {

    document.getElementById(
        'ta-super-admin-count'
    ).textContent = summary.super_admins ?? 0;

    document.getElementById(
        'ta-admin-count'
    ).textContent = summary.admins ?? 0;

    document.getElementById(
        'ta-developer-count'
    ).textContent = summary.developers ?? 0;

    document.getElementById(
        'ta-active-today-count'
    ).textContent = summary.active_today ?? 0;
}


// -----------------------------------------
// Render team members table
// -----------------------------------------
function renderTeamAccountsTable(members) {

    const tbody = document.getElementById(
        'team-accounts-tbody'
    );

    if (!tbody) return;

    if (!members.length) {
        tbody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center">
                    No team members found.
                </td>
            </tr>
        `;
        return;
    }

    const roleClasses = {
        SUPER_ADMIN: 'superadmin',
        ADMIN: 'admin',
        DEVELOPER: 'developer'
    };

    tbody.innerHTML = members.map(member => {

        const name = escapeTeamHTML(member.name);
        const email = escapeTeamHTML(member.email);
        const role = escapeTeamHTML(member.role_label);
        const reportsTo = escapeTeamHTML(
            member.reports_to_name || '—'
        );

        const lastLogin = escapeTeamHTML(
            member.last_login || 'Never'
        );

        const initials = escapeTeamHTML(
            getTeamInitials(member.name)
        );

        const roleClass = roleClasses[member.role] || '';

        const isActive = member.is_active;

        return `
            <tr>

                <td>
                    <div class="name-chip">
                        <div class="t-avatar" style="position:static;">
                            ${initials}
                        </div>
                        ${name}
                    </div>
                </td>

                <td>${email}</td>

                <td>
                    <span class="role-badge ${roleClass}">
                        ${role}
                    </span>
                </td>

                <td>${reportsTo}</td>

                <td>${lastLogin}</td>

                <td>
                    <div class="status-dot-cell">
                        <div class="d"
                             style="background:${isActive ? '#27835f' : '#dc3545'};">
                        </div>
                        ${isActive ? 'Active' : 'Inactive'}
                    </div>
                </td>

                <td>
                    <div class="row-actions">
                        <div class="ra-mini"
                             title="Edit member"
                             onclick="openEditTeamMember(${Number(member.id)})">
                            ✎
                        </div>
                    </div>
                </td>

            </tr>
        `;

    }).join('');
}

function selectAssignee(userId, encodedName) {

    const name = decodeURIComponent(encodedName);

    // Save actual database user ID
    selectedAssigneeId = userId;

    // Reuse your existing chip functionality
    selectTeamMember('assignto', name);

}
function openTeamDropdown(id){ filterTeamSearch(id); }
function closeTeamDropdown(id){
  const dropdown = document.getElementById('ts-'+id+'-dropdown');
  if(dropdown) dropdown.classList.remove('open');
}
function selectTeamMember(id, name) {

    const state = teamSearchState[id];
    if (!state) return;

    const member = (state.users || []).find(
        user => user.name === name
    );

    if (state.useRoster) {
        if (!state.selectedIds.includes(name) && state.users.some(user => user.id === name)) {
            state.selectedIds.push(name);
        }
    } else if (state.mode === 'single') {
        state.selected = [name];
        state.selectedIds = member ? [member.id] : [];
    } else if (!state.selected.includes(name)) {

        state.selected.push(name);

        if (member) {
            state.selectedIds.push(member.id);
        }
    }

    const input = document.getElementById('ts-' + id + '-input');

    if (input) input.value = '';

    renderTeamChips(id);

    if (state.mode === 'single') {
        closeTeamDropdown(id);
    } else {
        filterTeamSearch(id);
    }
}
function removeTeamMember(id, name) {
    const state = teamSearchState[id];
    if (!state) return;

    if (state.useRoster) {
        state.selectedIds = state.selectedIds.filter(userId => userId !== name);
        renderTeamChips(id);
        return;
    }

    // Find the selected member in dynamically loaded users
    const member = (state.users || []).find(user => user.name === name);

    // Remove selected name
    state.selected = (state.selected || []).filter(n => n !== name);

    // Remove selected ID, if available
    if (member && Array.isArray(state.selectedIds)) {
        state.selectedIds = state.selectedIds.filter(
            userId => String(userId) !== String(member.id)
        );
    }

    renderTeamChips(id);
}

// ===== All Users: search-gated list =====
const USERS_DATA = [
  {name:'Alina Kluiko', email:'alina@themaine.ae', account:'The Maine', scope:'The Maine Dubai / Dubai Marina', type:'Manager', lastLogin:'2026-08-13 09:58', ip:'90.184.22.77', status:'Active'},
  {name:'Sophie Carter', email:'sophie.c@themaine.ae', account:'The Maine', scope:'The Maine Abu Dhabi / Corniche', type:'User', lastLogin:'2026-08-12 14:20', ip:'41.202.11.63', status:'Active'},
  {name:'James Wolfe', email:'james.w@themaine.ae', account:'The Maine', scope:'The Maine Riyadh / Riyadh Downtown', type:'Supervisor', lastLogin:'2026-08-11 08:05', ip:'188.55.4.19', status:'Active'},
  {name:'Dana Speirs', email:'dana@themaine.ae', account:'The Maine', scope:'The Maine Dubai / JBR', type:'Online User', lastLogin:'2026-08-13 07:41', ip:'5.32.188.140', status:'Active'},
  {name:'Karim Aziz', email:'karim@themaine.ae', account:'The Maine', scope:'The Maine Dubai / Dubai Marina', type:'Admin', lastLogin:'2026-08-13 11:02', ip:'94.204.10.5', status:'Active'},
  {name:'Noor Haddad', email:'noor@jaresorts.com', account:'JA The Resort & Hotels', scope:'JA Beach Hotel / Beach Wing', type:'HR', lastLogin:'2026-08-10 16:33', ip:'176.45.9.201', status:'Active'},
  {name:'Faisal Rahman', email:'faisal@jaresorts.com', account:'JA The Resort & Hotels', scope:'JA Ocean View / Ocean Tower', type:'Department Head', lastLogin:'2026-08-12 12:11', ip:'176.45.9.202', status:'Active'},
  {name:'Layla Nasser', email:'layla@jaresorts.com', account:'JA The Resort & Hotels', scope:'JA Palm Tower', type:'Corporate', lastLogin:'2026-08-09 10:00', ip:'176.45.9.203', status:'Active'},
  {name:'Tariq Odeh', email:'tariq@jaresorts.com', account:'JA The Resort & Hotels', scope:'JA Beach Hotel / Pool Deck', type:'User', lastLogin:'2026-06-02 09:14', ip:'—', status:'Not Active'},
  {name:'Amjad Barakat', email:'amjad@brunchandcake.com', account:'Orange Hospitality', scope:'Orange Café / Business Bay Café', type:'Manager', lastLogin:'2026-08-13 08:47', ip:'2.50.88.14', status:'Active'},
  {name:'Reem Fares', email:'reem@orangehosp.com', account:'Orange Hospitality', scope:'Orange Bistro / JLT Bistro', type:'User', lastLogin:'2026-08-12 19:22', ip:'2.50.88.15', status:'Active'},
  {name:'Yousef Nabhan', email:'yousef@orangehosp.com', account:'Orange Hospitality', scope:'Orange Lounge', type:'Supervisor', lastLogin:'2026-05-14 09:00', ip:'—', status:'Not Active'},
  {name:'Salma Idris', email:'salma@orangehosp.com', account:'Orange Hospitality', scope:'Orange Rooftop', type:'Online User', lastLogin:'2026-08-13 10:15', ip:'2.50.88.16', status:'Active'},
  {name:'Priya Suresh', email:'priya@donefyi-academy.com', account:'Hospitality Academy by Done!', scope:'Corporate Academy / HQ', type:'Corporate', lastLogin:'2026-08-13 09:00', ip:'80.94.10.2', status:'Active'},
  {name:'Ahmed Salim', email:'ahmed@donefyi-academy.com', account:'Hospitality Academy by Done!', scope:'Corporate Academy / HQ', type:'Admin', lastLogin:'2026-08-13 09:05', ip:'80.94.10.3', status:'Active'},
  {name:'Jane Dowel', email:'jane.dowel@trial-account.com', account:'Free Trial', scope:'Trial Brand', type:'User', lastLogin:'2026-08-13 10:21', ip:'154.239.18.204', status:'Active'}
];
let currentUserTab = 'active';
function showUserTab(el, name){
  el.closest('.status-tabs').querySelectorAll('.stab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  currentUserTab = name;
  document.querySelectorAll('.user-tab-panel').forEach(p=>p.style.display='none');
  document.getElementById('user-tab-'+name).style.display='block';
  filterUsers();
}
function filterUsers(){
  const search = document.getElementById('user-search-input').value.trim().toLowerCase();
  const accFilter = document.getElementById('uf-account').value;
  const typeFilter = document.getElementById('uf-usertype').value;
  const statusFilter = document.getElementById('uf-status').value;
  const hint = document.getElementById('user-search-hint');
  const statusBucket = currentUserTab === 'active' ? 'Active' : 'Not Active';
  const tbody = document.getElementById(currentUserTab === 'active' ? 'user-rows-active' : 'user-rows-inactive');
  const countEl = document.getElementById(currentUserTab === 'active' ? 'user-count-active' : 'user-count-inactive');

  const hasOtherFilter = accFilter || typeFilter || statusFilter;
  if(search.length < 3 && !hasOtherFilter){
    hint.textContent = 'Enter at least 3 characters to search — with 7,600+ users, we don\'t list everyone by default.';
    tbody.innerHTML = '';
    countEl.textContent = 'Type to search users';
    return;
  }
  hint.textContent = '';
  const results = USERS_DATA.filter(u=>{
    if(u.status !== statusBucket) return false;
    if(search.length >= 3 && !(u.name.toLowerCase().includes(search) || u.email.toLowerCase().includes(search))) return false;
    if(accFilter && u.account !== accFilter) return false;
    if(typeFilter && u.type !== typeFilter) return false;
    if(statusFilter && u.status !== statusFilter) return false;
    return true;
  });
  if(currentUserTab === 'active'){
    tbody.innerHTML = results.map(u=>`<tr><td><b>${u.name}</b></td><td>${u.email}</td><td>${u.account}</td><td>${u.scope}</td><td>${u.type}</td><td>${u.lastLogin}</td><td style="font-family:'IBM Plex Mono',monospace; font-size:10.5px;">${u.ip}</td><td><div class="row-actions"><div class="ra-mini">👁</div><div class="ra-mini">✎</div><div class="ra-mini danger">🗑</div></div></td></tr>`).join('');
  } else {
    tbody.innerHTML = results.map(u=>`<tr><td><b>${u.name}</b></td><td>${u.email}</td><td>${u.account}</td><td>${u.type}</td><td>${u.lastLogin}</td><td><div class="row-actions"><div class="ra-mini">↺</div><div class="ra-mini danger">🗑</div></div></td></tr>`).join('');
  }
  countEl.textContent = results.length ? `Showing ${results.length} of ${results.length} matching entries` : 'No users match this search';
}

// ===== Add User: cascading Account → Brand → Location =====
const ACCOUNT_BRAND_MAP = {
  'Hospitality Academy by Done!': ['Corporate Academy'],
  'The Maine': ['The Maine Dubai','The Maine Abu Dhabi','The Maine Riyadh'],
  'JA The Resort & Hotels': ['JA Beach Hotel','JA Ocean View','JA Palm Tower','JA Lakeside','JA Mountain Lodge','JA City Suites','JA Desert Retreat'],
  'Orange Hospitality': ['Orange Café','Orange Bistro','Orange Lounge','Orange Rooftop'],
  'Free Trial': ['Trial Brand']
};
const BRAND_LOCATION_MAP = {
  'Corporate Academy': ['HQ'],
  'The Maine Dubai': ['Dubai Marina','JBR'],
  'The Maine Abu Dhabi': ['Corniche'],
  'The Maine Riyadh': ['Riyadh Downtown'],
  'JA Beach Hotel': ['Beach Wing','Pool Deck'],
  'JA Ocean View': ['Ocean Tower'],
  'JA Palm Tower': ['Palm Tower Main'],
  'JA Lakeside': ['Lakeside Main'],
  'JA Mountain Lodge': ['Lodge Main'],
  'JA City Suites': ['City Suites Main'],
  'JA Desert Retreat': ['Desert Main'],
  'Orange Café': ['Dubai Marina Café','Business Bay Café'],
  'Orange Bistro': ['JLT Bistro'],
  'Orange Lounge': ['Lounge Main'],
  'Orange Rooftop': ['Rooftop Main'],
  'Trial Brand': ['Trial Location']
};
let auSelectedAccount = null, auSelectedBrands = [], auSelectedLocations = [];

function openAccountDropdown(){ filterAccountSearch(); }
function filterAccountSearch(){
  const input = document.getElementById('ts-auaccount-input');
  const query = input.value.trim().toLowerCase();
  const dropdown = document.getElementById('ts-auaccount-dropdown');
  const results = Object.keys(ACCOUNT_BRAND_MAP).filter(a=>a.toLowerCase().includes(query));
  dropdown.innerHTML = results.length ? results.map(a=>`<div class="ts-option" onmousedown="selectAccountForUser('${a.replace(/'/g,"\\'")}')"><div class="a">${a.slice(0,2).toUpperCase()}</div><div class="ts-option-main"><b>${a}</b><span>${ACCOUNT_BRAND_MAP[a].length} brand(s)</span></div></div>`).join('') : `<div class="ts-empty-note">No account matches "${tmEscape(input.value)}"</div>`;
  dropdown.classList.add('open');
}
function selectAccountForUser(name){
  auSelectedAccount = name;
  auSelectedBrands = [];
  auSelectedLocations = [];
  document.getElementById('ts-auaccount-chips').innerHTML = `<div class="ts-chip"><div class="a">${name.slice(0,2).toUpperCase()}</div>${name}<span class="rm" onmousedown="clearAccountForUser()">✕</span></div>`;
  document.getElementById('ts-auaccount-input').value = '';
  document.getElementById('ts-auaccount-input').style.display = 'none';
  closeTeamDropdown('auaccount');
  document.getElementById('ts-aubrand-input').disabled = false;
  document.getElementById('au-brand-hint').textContent = '';
  renderBrandChips();
  renderLocationChips();
  document.getElementById('ts-auloc-input').disabled = true;
  document.getElementById('au-loc-hint').textContent = '— pick a brand first';
  updateAUSummary();
}
function clearAccountForUser(){
  auSelectedAccount = null; auSelectedBrands = []; auSelectedLocations = [];
  document.getElementById('ts-auaccount-chips').innerHTML = '';
  document.getElementById('ts-auaccount-input').style.display = 'block';
  document.getElementById('ts-aubrand-input').disabled = true;
  document.getElementById('au-brand-hint').textContent = '— pick an account first';
  document.getElementById('ts-auloc-input').disabled = true;
  document.getElementById('au-loc-hint').textContent = '— pick a brand first';
  renderBrandChips(); renderLocationChips();
  updateAUSummary();
}
function openBrandDropdown(){ if(auSelectedAccount) filterBrandSearch(); }
function filterBrandSearch(){
  if(!auSelectedAccount) return;
  const input = document.getElementById('ts-aubrand-input');
  const query = input.value.trim().toLowerCase();
  const dropdown = document.getElementById('ts-aubrand-dropdown');
  const available = (ACCOUNT_BRAND_MAP[auSelectedAccount]||[]).filter(b=>!auSelectedBrands.includes(b) && b.toLowerCase().includes(query));
  dropdown.innerHTML = available.length ? available.map(b=>`<div class="ts-option" onmousedown="selectBrandForUser('${b.replace(/'/g,"\\'")}')"><div class="a">${b.slice(0,2).toUpperCase()}</div><div class="ts-option-main"><b>${b}</b></div></div>`).join('') : `<div class="ts-empty-note">No more brands to add</div>`;
  dropdown.classList.add('open');
}
function selectBrandForUser(name){
  if(!auSelectedBrands.includes(name)) auSelectedBrands.push(name);
  auSelectedLocations = [];
  document.getElementById('ts-aubrand-input').value = '';
  renderBrandChips();
  renderLocationChips();
  document.getElementById('ts-auloc-input').disabled = false;
  document.getElementById('au-loc-hint').textContent = '';
  filterBrandSearch();
  updateAUSummary();
}
function removeBrandForUser(name){
  auSelectedBrands = auSelectedBrands.filter(b=>b!==name);
  auSelectedLocations = [];
  renderBrandChips(); renderLocationChips();
  if(auSelectedBrands.length === 0){ document.getElementById('ts-auloc-input').disabled = true; document.getElementById('au-loc-hint').textContent = '— pick a brand first'; }
  updateAUSummary();
}
function renderBrandChips(){
  document.getElementById('ts-aubrand-chips').innerHTML = auSelectedBrands.map(b=>`<div class="ts-chip"><div class="a">${b.slice(0,2).toUpperCase()}</div>${b}<span class="rm" onmousedown="removeBrandForUser('${b.replace(/'/g,"\\'")}')">✕</span></div>`).join('');
}
function openLocationDropdown(){ if(auSelectedBrands.length) filterLocationSearch(); }
function filterLocationSearch(){
  if(!auSelectedBrands.length) return;
  const input = document.getElementById('ts-auloc-input');
  const query = input.value.trim().toLowerCase();
  const dropdown = document.getElementById('ts-auloc-dropdown');
  let allLocs = [];
  auSelectedBrands.forEach(b=> allLocs = allLocs.concat((BRAND_LOCATION_MAP[b]||[]).map(l=> ({loc:l, brand:b}) )));
  const available = allLocs.filter(x=> !auSelectedLocations.includes(x.loc) && x.loc.toLowerCase().includes(query));
  dropdown.innerHTML = available.length ? available.map(x=>`<div class="ts-option" onmousedown="selectLocationForUser('${x.loc.replace(/'/g,"\\'")}')"><div class="a">📍</div><div class="ts-option-main"><b>${x.loc}</b><span>${x.brand}</span></div></div>`).join('') : `<div class="ts-empty-note">No more locations to add</div>`;
  dropdown.classList.add('open');
}
function selectLocationForUser(name){
  if(!auSelectedLocations.includes(name)) auSelectedLocations.push(name);
  document.getElementById('ts-auloc-input').value = '';
  renderLocationChips();
  filterLocationSearch();
  updateAUSummary();
}
function removeLocationForUser(name){
  auSelectedLocations = auSelectedLocations.filter(l=>l!==name);
  renderLocationChips();
  updateAUSummary();
}
function renderLocationChips(){
  document.getElementById('ts-auloc-chips').innerHTML = auSelectedLocations.map(l=>`<div class="ts-chip"><div class="a">📍</div>${l}<span class="rm" onmousedown="removeLocationForUser('${l.replace(/'/g,"\\'")}')">✕</span></div>`).join('');
}
function setAUField(field, value, el){
  el.closest('.ca-bill-toggle').querySelectorAll('.ca-bill-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  if(field === 'active') document.getElementById('au-sum-active').textContent = value;
}
function updateAUSummary(){
  document.getElementById('au-sum-account').textContent = auSelectedAccount || '—';
  document.getElementById('au-sum-brands').textContent = auSelectedBrands.length;
  document.getElementById('au-sum-locations').textContent = auSelectedLocations.length;
}
document.getElementById('au-usertype')?.addEventListener('change', e=>{
  document.getElementById('au-sum-usertype').textContent = e.target.value;
});

function submitAddUser(){
  const first = document.getElementById('au-first').value.trim();
  const last = document.getElementById('au-last').value.trim();
  const email = document.getElementById('au-email').value.trim();
  if(!first || !email){ alert('First name and email are required.'); return; }
  if(!auSelectedAccount){ alert('Choose an account before adding this user.'); return; }

  const scopeParts = [];
  if(auSelectedBrands.length) scopeParts.push(auSelectedBrands.join(', '));
  if(auSelectedLocations.length) scopeParts.push(auSelectedLocations.join(', '));
  const scope = scopeParts.length ? scopeParts.join(' / ') : auSelectedAccount;
  const status = document.getElementById('au-sum-active').textContent;
  const userType = document.getElementById('au-usertype').value;

  USERS_DATA.unshift({
    name: `${first} ${last}`.trim(),
    email: email,
    account: auSelectedAccount,
    scope: scope,
    type: userType,
    lastLogin: '—',
    ip: '—',
    status: status
  });

  const note = document.getElementById('au-created-note');
  note.style.display = 'block';
  setTimeout(()=>{
    note.style.display = 'none';
    switchViewByName('userslist');
    document.getElementById('user-search-input').value = first;
    if(status === 'Not active'){
      document.querySelectorAll('#view-userslist .stab').forEach(t=>t.classList.remove('active'));
      document.querySelectorAll('#view-userslist .stab')[1].classList.add('active');
      currentUserTab = 'inactive';
      document.querySelectorAll('.user-tab-panel').forEach(p=>p.style.display='none');
      document.getElementById('user-tab-inactive').style.display='block';
    }
    filterUsers();
    const firstRow = document.querySelector(currentUserTab==='active' ? '#user-rows-active tr' : '#user-rows-inactive tr');
    if(firstRow) firstRow.classList.add('flash-row');
  }, 900);
}

// ===== Create Item: functional uploads =====
function handleImageUpload(e) {

    const files = Array.from(e.target.files);

    files.forEach(file => {

        if (!file.type.startsWith('image/')) {
            return;
        }

        selectedImageFiles.push(file);
    });

    renderImagePreviews();

    // Reset input so the same file can be selected again if needed.
    e.target.value = '';
}
function renderImagePreviews() {

    const thumbs = document.getElementById('citem-img-thumbs');

    thumbs.innerHTML = '';

    selectedImageFiles.forEach((file, index) => {

        const url = URL.createObjectURL(file);

        const div = document.createElement('div');
        div.className = 'upload-thumb';

        const img = document.createElement('img');
        img.src = url;
        img.alt = file.name;

        const remove = document.createElement('div');
        remove.className = 'upload-thumb-remove';
        remove.textContent = '✕';

        remove.addEventListener('click', function() {

            URL.revokeObjectURL(url);

            selectedImageFiles.splice(index, 1);

            renderImagePreviews();
        });

        div.appendChild(img);
        div.appendChild(remove);

        thumbs.appendChild(div);
    });
}


function handleVideoUpload(e) {

    const file = e.target.files[0];

    if (!file) return;

    if (!file.type.startsWith('video/')) {

        alert('Please select a valid video.');

        e.target.value = '';
        return;
    }

    selectedVideoFile = file;

    renderVideoPreview();

    e.target.value = '';
}

function renderVideoPreview() {

    const preview = document.getElementById('citem-video-preview');

    preview.innerHTML = '';

    if (!selectedVideoFile) return;

    const url = URL.createObjectURL(selectedVideoFile);

    const wrapper = document.createElement('div');
    wrapper.className = 'video-preview-wrap';

    const video = document.createElement('video');
    video.src = url;
    video.controls = true;

    const filename = document.createElement('div');
    filename.className = 'video-filename';
    filename.textContent = selectedVideoFile.name;

    const remove = document.createElement('div');
    remove.className = 'video-preview-remove';
    remove.textContent = 'Remove video';

    remove.addEventListener('click', function() {

        URL.revokeObjectURL(url);

        clearVideoUpload();
    });

    wrapper.appendChild(video);
    wrapper.appendChild(filename);
    wrapper.appendChild(remove);

    preview.appendChild(wrapper);
}

function clearVideoUpload() {

    selectedVideoFile = null;

    document.getElementById('citem-video-preview').innerHTML = '';
}

function resetUploads() {

    selectedImageFiles = [];
    selectedVideoFile = null;

    document.getElementById('citem-img-thumbs').innerHTML = '';
    document.getElementById('citem-video-preview').innerHTML = '';
}
function setupDropzone(zoneId, inputId){
  const zone = document.getElementById(zoneId), input = document.getElementById(inputId);
  if(!zone || !input) return;
  zone.addEventListener('dragover', e=>{ e.preventDefault(); zone.classList.add('dragover'); });
  zone.addEventListener('dragleave', ()=> zone.classList.remove('dragover'));
  zone.addEventListener('drop', e=>{
    e.preventDefault();
    zone.classList.remove('dragover');
    input.files = e.dataTransfer.files;
    input.dispatchEvent(new Event('change'));
  });
}
setupDropzone('citem-img-zone','citem-img-input');
setupDropzone('citem-video-zone','citem-video-input');

// ===== View switching =====
function switchView(name, subEl) {

    // Hide all views
    document.querySelectorAll('.view').forEach(v => {
        v.classList.remove('active');
    });

    // Activate selected view
    const selectedView = document.getElementById('view-' + name);

    if (!selectedView) {
        console.error('View not found: view-' + name);
        return;
    }

    selectedView.classList.add('active');

    // Update navigation active states
    document.querySelectorAll('.rnav-item').forEach(i => {
        i.classList.remove('active');
    });

    document.querySelectorAll('.rnav-sub-item').forEach(i => {
        i.classList.remove('active');
    });

    if (subEl) {
        subEl.classList.add('active');
    }

    // Load Task Manager when clicked
    if (name === 'taskmanager') {
        loadTaskManager();
    }

    if (name === 'teamaccounts') {
        loadTeamAccounts();
    }

    if (name === 'accesspermissions') {
        loadPermissions();
    }
    if (name === 'devreport') {
        loadDevelopmentReport();
    }
    if (name === 'summary') {
        loadSummary('daily');
    }
    if (name === 'weeklymeeting') {
        loadMeetings();
    }

    if(name === 'timeoff'){
        loadTimeOffDashboard();
        loadLeaveCalendar();
    }
    if (name === 'accountlist') {
        initializeAccountsDashboard();
        loadAccountsDashboard();
    }
}


// ================================================
// TASK MANAGER - API INTEGRATION
// ================================================

let tmCurrentCategory = 'ticket';
let tmCurrentStatus = 'all';
let tmCurrentPage = 1;
let tmPageSize = 25;
let tmSearchTimer = null;
let tmRequestNumber = 0;

const tmCategoryTypes = {
    ticket: 'BUG_FIXING',
    instant: 'INSTANT',
    development: 'DEVELOPMENT',
    future: 'FUTURE'
};

const tmStatusLabels = {
    0: 'Open',
    1: 'In Progress',
    2: 'In Review',
    3: 'Completed',
    5: 'Verified'
};

const tmStatusClasses = {
    0: 'low',
    1: 'mid',
    2: 'mid',
    3: 'high',
    5: 'high'
};

const tmStatusIcons = {
    0: '🔴',
    1: '🔵',
    2: '🟡',
    3: '✅',
    5: '🟢'
};

// Escape database values before inserting into HTML
function tmEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, function(char) {
        return {
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#039;'
        }[char];
    });
}

// Generate item number based on category
function tmItemNumber(task) {
    const prefixes = {
        BUG_FIXING: 'TT',
        INSTANT: 'IF',
        DEVELOPMENT: 'DV',
        FUTURE: 'FU'
    };

    const prefix = prefixes[task.type] || 'TK';
    return prefix + String(task.id).padStart(6, '0');
}

// Format date
function tmFormatDate(dateValue) {
    if (!dateValue) return '-';

    const date = new Date(dateValue.replace(' ', 'T'));

    if (isNaN(date.getTime())) return dateValue;

    return date.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: 'numeric'
    });
}

// ================================================
// LOAD TASK MANAGER
// ================================================

function loadTaskManager() {
    tmCurrentPage = 1;
    fetchTaskManager();
}

// ================================================
// FETCH TASKS
// ================================================

async function fetchTaskManager() {
    const requestNumber = ++tmRequestNumber;

    const params = new URLSearchParams({
        category: tmCurrentCategory,
        status: tmCurrentStatus,
        page: tmCurrentPage,
        page_size: tmPageSize,
        search: document.getElementById('tm-search')?.value || ''
    });

    try {
        const response = await fetch(
            `/taskmanager/api/list/?${params.toString()}`,
            {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            }
        );

        if (!response.ok) {
            throw new Error(`HTTP error: ${response.status}`);
        }

        const data = await response.json();

        // Ignore older responses if a newer request was sent
        if (requestNumber !== tmRequestNumber) return;

        if (!data.status) {
            console.error(data.message || 'Unable to load tasks');
            return;
        }

        renderTMCategoryCounts(data.category_counts);
        renderTMStatusCounts(data.status_counts);

        renderTMTasks(data.tasks || [], tmCurrentCategory);

        renderTMPagination(data.pagination);

        const totalElement = document.getElementById('tm-total-records');

        if (totalElement) {
            totalElement.textContent =
                `Total: ${data.pagination.total_records}`;
        }

    } catch (error) {
        if (requestNumber !== tmRequestNumber) return;

        console.error('Task Manager API Error:', error);
    }
}


// ================================================
// CATEGORY COUNTS
// ================================================

function renderTMCategoryCounts(counts) {

    const mapping = {
        ticket: 'ticket',
        instant: 'instant',
        development: 'development',
        future: 'future'
    };

    Object.keys(mapping).forEach(function(category) {

        const element = document.getElementById(
            'tm-count-' + category
        );

        if (element) {
            element.textContent = counts[mapping[category]] ?? 0;
        }
    });
}

// ================================================
// STATUS COUNTS
// ================================================

function renderTMStatusCounts(counts) {

    const mapping = {
        all: 'all',
        open: 'open',
        review: 'review',
        completed: 'completed',
        deleted: 'deleted'
    };

    Object.keys(mapping).forEach(function(status) {

        const element = document.getElementById(
            'tm-status-' + status
        );

        if (element) {
            element.textContent = counts[mapping[status]] ?? 0;
        }
    });
}

// ================================================
// RENDER TASK ROWS
// ================================================

function renderTMTasks(tasks, category) {

    const tbody = document.getElementById(
        'tm-tbody-' + category
    );

    if (!tbody) return;

    if (!tasks.length) {
        const columns = category === 'ticket' ? 7 : 8;

        tbody.innerHTML = `
            <tr>
                <td colspan="${columns}"
                    style="text-align:center; padding:30px;">
                    No tasks found.
                </td>
            </tr>
        `;

        return;
    }

    tbody.innerHTML = tasks.map(function(task) {

        const status = Number(task.status);
        const statusLabel = tmStatusLabels[status] || 'Unknown';
        const statusClass = tmStatusClasses[status] || 'mid';
        const statusIcon = tmStatusIcons[status] || '';

        const item = tmItemNumber(task);

        const description = tmEscape(task.description);
        const title = tmEscape(task.title);

        const createdBy = tmEscape(task.created_by_name);
        const assigned = tmEscape(task.assigned_name);

        const created = tmEscape(tmFormatDate(task.created));

        const deleted = Number(task.is_deleted) === 1;

        const statusHTML = deleted
            ? '<span class="prod-pill low">🗑 Deleted</span>'
            : `<span class="prod-pill ${statusClass}">
                    ${statusIcon} ${statusLabel}
               </span>`;

        
        const actionHTML = `
            <div class="tm-action-buttons">
                <button type="button"
                        class="tm-action-btn"
                        onclick="openTaskWorkspace(${task.id})"
                        title="View Task">
                    👁
                </button>

                <button type="button"
                        class="tm-action-btn tm-delete-btn"
                        onclick="deleteTask(${task.id}, event)"
                        title="Delete Task">
                    🗑
                </button>
            </div>
        `;


        // Task Ticket has no Assigned column
        if (category === 'ticket') {

            return `
                <tr data-status="${status}">
                    <td>${tmEscape(item)}</td>
                    <td>${createdBy}</td>
                    <td style="max-width:280px; white-space:normal;">${title}</td>
                    <td>
                        <div class="tm-description-cell">
                            ${task.description || ''}
                        </div>
                    </td>
                    <td>${created}</td>
                    <td>${statusHTML}</td>
                    <td>${actionHTML}</td>
                </tr>
            `;
        }

        return `
            <tr data-status="${status}">
                <td>${tmEscape(item)}</td>
                <td>${createdBy}</td>
                <td style="max-width:280px; white-space:normal;">${title}</td>
                <td>
                    <div class="tm-description-cell">
                        ${task.description || ''}
                    </div>
                </td>
                <td>${assigned}</td>
                <td>${created}</td>
                <td>${statusHTML}</td>
                <td>${actionHTML}</td>
            </tr>
        `;

    }).join('');
}


async function deleteTask(taskId, event) {

    event?.stopPropagation();

    if (!confirm('Are you sure you want to delete this task?')) {
        return;
    }

    try {
        const response = await fetch(
            `/taskmanager/api/delete/${taskId}/`,
            {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            }
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to delete task.');
        }

        // Refresh task list, category counts and status counts
        fetchTaskManager();

        alert(data.message);

    } catch (error) {
        console.error('Delete Task Error:', error);
        alert(error.message || 'Something went wrong.');
    }
}


// ================================================
// CATEGORY TAB CLICK
// ================================================

function showTMCat(button, category) {

    tmCurrentCategory = category;
    tmCurrentPage = 1;

    document.querySelectorAll('#tm-cat-tabs .ptab')
        .forEach(function(tab) {
            tab.classList.remove('active');
        });

    button.classList.add('active');

    document.querySelectorAll('.tm-cat-panel')
        .forEach(function(panel) {
            panel.style.display = 'none';
            panel.classList.remove('active');
        });

    const selectedPanel = document.getElementById(
        'tm-cat-' + category
    );

    if (selectedPanel) {
        selectedPanel.style.display = '';
        selectedPanel.classList.add('active');
    }

    fetchTaskManager();
}

// ================================================
// STATUS TAB CLICK
// ================================================

function showTMStatus(button, status) {

    tmCurrentStatus = status;
    tmCurrentPage = 1;

    document.querySelectorAll('#tm-status-tabs .stab')
        .forEach(function(tab) {
            tab.classList.remove('active');
        });

    button.classList.add('active');

    fetchTaskManager();
}

// ================================================
// SEARCH
// ================================================

function searchTaskManager() {

    clearTimeout(tmSearchTimer);

    tmSearchTimer = setTimeout(function() {

        tmCurrentPage = 1;
        fetchTaskManager();

    }, 400);
}

// ================================================
// PAGINATION
// ================================================

function renderTMPagination(pagination) {

    const container = document.getElementById('tm-pagination');

    if (!container) return;

    const current = pagination.current_page;
    const total = pagination.total_pages;

    if (total <= 1) {
        container.innerHTML = '';
        return;
    }

    container.innerHTML = `
        <button class="ra-mini"
            ${current <= 1 ? 'disabled' : ''}
            onclick="changeTMPage(${current - 1})">
            ‹
        </button>

        <span>
            Page ${current} of ${total}
        </span>

        <button class="ra-mini"
            ${current >= total ? 'disabled' : ''}
            onclick="changeTMPage(${current + 1})">
            ›
        </button>
    `;
}

function changeTMPage(page) {

    tmCurrentPage = page;
    fetchTaskManager();
}

function switchViewByName(name){
  document.querySelectorAll('.view').forEach(v=>v.classList.remove('active'));
  document.getElementById('view-'+name).classList.add('active');
  document.querySelectorAll('.rnav-item').forEach(i=>i.classList.remove('active'));
  document.querySelectorAll('.rnav-sub-item').forEach(i=>i.classList.remove('active'));

  if (name === 'taskmanager') {
        loadTaskManager();
    }
}
function jumpToInstantFix(){
  switchViewByName('dashboard');
  setTimeout(()=>{
    const col = document.querySelector('.board-col');
    if(col){
      col.scrollIntoView({behavior:'smooth', block:'center'});
      col.classList.add('flash-highlight');
      setTimeout(()=>col.classList.remove('flash-highlight'), 1200);
    }
  }, 60);
}
function toggleDevelopers(el){
  el.classList.toggle('expanded');
  document.getElementById('dev-sub').classList.toggle('open');
}
function toggleAccounts(el){
  el.classList.toggle('expanded');
  document.getElementById('acc-sub').classList.toggle('open');
}
function toggleUsers(el){
  el.classList.toggle('expanded');
  document.getElementById('usr-sub').classList.toggle('open');
}
function toggleMarketing(el){
  el.classList.toggle('expanded');
  document.getElementById('mkt-sub').classList.toggle('open');
}

// ===== Account Owners =====
(() => {
  const view = document.getElementById('view-accountowners');
  const form = document.getElementById('ao-form');
  const table = document.getElementById('ao-table-body');
  const status = document.getElementById('ao-status');
  const submit = document.getElementById('ao-submit');
  const cancel = document.getElementById('ao-cancel');
  const heading = document.getElementById('ao-heading');
  let selected = null;
  let busy = false;

  function setEditOwner(owner) {
    selected = owner?.id ?? null;
    form.reset();
    if (owner) {
      for (const name of ['first_name', 'last_name', 'email', 'phone']) {
        form.elements.namedItem(name).value = owner[name];
      }
      form.elements.namedItem('first_name').focus();
    }
    heading.textContent = owner ? 'Edit Account Owner' : 'Create Account Owner';
    submit.textContent = owner ? 'Save changes' : 'Create Account Owner';
    cancel.hidden = !owner;
  }

  function renderOwners(owners) {
    table.replaceChildren();
    for (const owner of owners) {
      const row = table.insertRow();
      for (const value of [`${owner.first_name} ${owner.last_name}`, owner.email, owner.phone, owner.accounts_owned]) {
        row.insertCell().textContent = value;
      }
      const actions = row.insertCell();
      const edit = document.createElement('button');
      edit.type = 'button';
      edit.className = 'ra-mini';
      edit.textContent = 'Edit';
      edit.addEventListener('click', () => setEditOwner(owner));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'ra-mini danger';
      remove.textContent = 'Delete';
      remove.addEventListener('click', () => {
        if (confirm(`Delete ${owner.first_name} ${owner.last_name}?`)) {
          requestOwners({action: 'delete', id: owner.id});
        }
      });
      actions.append(edit, remove);
    }
    if (!owners.length) {
      const cell = table.insertRow().insertCell();
      cell.colSpan = 5;
      cell.textContent = 'No account owners yet.';
    }
    document.getElementById('ao-count').textContent = `${owners.length} owner${owners.length === 1 ? '' : 's'}`;

    const dropdown = document.getElementById('ca-account-owner');
    const previous = dropdown.value;
    dropdown.replaceChildren(new Option('Select owner', ''), ...owners.map(owner =>
      new Option(`${owner.first_name} ${owner.last_name}`, owner.id)
    ));
    dropdown.value = Array.from(dropdown.options).some(option => option.value === previous) ? previous : '';
  }

  async function requestOwners(data) {
    if (busy) return;
    busy = true;
    submit.disabled = true;
    if (data) status.textContent = 'Saving...';
    try {
      const response = await fetch(view.dataset.ownersUrl, data ? {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getAccountCSRFToken()},
        body: JSON.stringify(data),
      } : {cache: 'no-store'});
      if (response.redirected) throw new Error('Sign in again to manage account owners.');
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not load account owners.');
      renderOwners(result.owners);
      if (data) {
        if (data.action !== 'delete' || selected === data.id) setEditOwner(null);
        status.textContent = data.action === 'delete' ? 'Owner deleted.' : 'Owner saved.';
      } else {
        status.textContent = '';
      }
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? 'Could not load account owners.' : error.message;
      if (!data) {
        table.replaceChildren();
        const cell = table.insertRow().insertCell();
        cell.colSpan = 5;
        cell.textContent = 'Unable to load owners.';
      }
    } finally {
      busy = false;
      submit.disabled = false;
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    requestOwners({
      ...Object.fromEntries(new FormData(form)),
      action: selected === null ? 'create' : 'update',
      id: selected,
    });
  });
  cancel.addEventListener('click', () => setEditOwner(null));
  new MutationObserver(() => {
    if (view.classList.contains('active')) requestOwners();
  }).observe(view, {attributes: true, attributeFilter: ['class']});
})();


// ===== Regions =====
(() => {
  const view = document.getElementById('view-regions');
  const form = document.getElementById('rg-form');
  const table = document.getElementById('rg-table-body');
  const status = document.getElementById('rg-status');
  const submit = document.getElementById('rg-submit');
  const cancel = document.getElementById('rg-cancel');
  const heading = document.getElementById('rg-heading');
  const dropdown = document.getElementById('ca-region');
  let selected = null;
  let busy = false;

  function setEditRegion(region) {
    selected = region?.id ?? null;
    form.reset();
    if (region) {
      form.elements.namedItem('name').value = region.name;
      form.elements.namedItem('license_share').value = region.license_share ?? '';
      form.elements.namedItem('name').focus();
    }
    heading.textContent = region ? 'Edit Region' : 'Create Region';
    submit.textContent = region ? 'Save changes' : 'Create Region';
    cancel.hidden = !region;
  }

  function renderRegions(regions) {
    table.replaceChildren();
    for (const region of regions) {
      const row = table.insertRow();
      const share = region.license_share === null ? 'Not set' : `${region.license_share}%`;
      for (const value of [region.name, share, region.accounts, region.partners]) {
        row.insertCell().textContent = value;
      }
      const actions = row.insertCell();
      const edit = document.createElement('button');
      edit.type = 'button';
      edit.className = 'ra-mini';
      edit.textContent = 'Edit';
      edit.addEventListener('click', () => setEditRegion(region));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'ra-mini danger';
      remove.textContent = 'Delete';
      remove.addEventListener('click', () => {
        if (confirm(`Delete ${region.name}?`)) requestRegions({action: 'delete', id: region.id});
      });
      actions.append(edit, remove);
    }
    if (!regions.length) {
      const cell = table.insertRow().insertCell();
      cell.colSpan = 5;
      cell.textContent = 'No regions yet.';
    }
    document.getElementById('rg-count').textContent = `${regions.length} region${regions.length === 1 ? '' : 's'}`;

    const previous = dropdown.value;
    dropdown.replaceChildren(new Option('Select region', ''), ...regions.map(region => {
      const option = new Option(region.name, region.id);
      if (region.license_share !== null) option.dataset.licenseShare = region.license_share;
      return option;
    }));
    dropdown.value = Array.from(dropdown.options).some(option => option.value === previous) ? previous : '';
    const regionForPartner = document.getElementById('pt-region');
    const partnerRegion = regionForPartner.value;
    regionForPartner.replaceChildren(new Option('Select region', ''), ...regions.map(region => new Option(region.name, region.id)));
    regionForPartner.value = Array.from(regionForPartner.options).some(option => option.value === partnerRegion) ? partnerRegion : '';
  }

  async function requestRegions(data) {
    if (busy) return;
    busy = true;
    submit.disabled = true;
    if (data) status.textContent = 'Saving...';
    try {
      const response = await fetch(view.dataset.regionsUrl, data ? {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': getAccountCSRFToken()},
        body: JSON.stringify(data),
      } : {cache: 'no-store'});
      if (response.redirected) throw new Error('Sign in again to manage regions.');
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not load regions.');
      renderRegions(result.regions);
      if (data && (data.action !== 'delete' || selected === data.id)) setEditRegion(null);
      status.textContent = data ? (data.action === 'delete' ? 'Region deleted.' : 'Region saved.') : '';
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? 'Could not load regions.' : error.message;
      if (!data) {
        table.replaceChildren();
        const cell = table.insertRow().insertCell();
        cell.colSpan = 5;
        cell.textContent = 'Unable to load regions.';
      }
    } finally {
      busy = false;
      submit.disabled = false;
    }
  }

  form.addEventListener('submit', event => {
    event.preventDefault();
    requestRegions({
      ...Object.fromEntries(new FormData(form)),
      action: selected === null ? 'create' : 'update',
      id: selected,
    });
  });
  cancel.addEventListener('click', () => setEditRegion(null));
  dropdown.addEventListener('change', () => {
    const value = dropdown.value ? dropdown.selectedOptions[0]?.dataset.licenseShare : '0';
    if (value === undefined) return;
    const [globalShare, regionShare, partnerShare] = document
      .querySelector('#view-createaccount .ca-split-row')
      .querySelectorAll('.ca-split-input');
    if (!partnerShare) return;
    regionShare.value = value;
    globalShare.value = 100 - Number(value) - Number(partnerShare.value || 0);
  });
  new MutationObserver(() => {
    if (view.classList.contains('active')) requestRegions();
  }).observe(view, {attributes: true, attributeFilter: ['class']});
})();


// ===== Partners =====
(() => {
  const view = document.getElementById('view-partners');
  const form = document.getElementById('pt-form');
  const table = document.getElementById('pt-table-body');
  const status = document.getElementById('pt-status');
  const submit = document.getElementById('pt-submit');
  const cancel = document.getElementById('pt-cancel');
  const pathNames = {path1: 'Path 1', path2: 'Path 2', commission: 'Commission'};
  const explainer = document.getElementById('pt-path-explainer');
  const dropzone = document.getElementById('pt-agreement-drop');
  const fileInput = form.elements.agreement;
  const fileStatus = document.getElementById('pt-agreement-selection');
  const pathHelp = {
    path1: 'The largest share is in year 1, then it steps down at renewal.',
    path2: 'A lighter declining schedule for partners who stay involved after the initial sale.',
    commission: 'A flat percentage for as long as the account stays active.',
  };
  let selected = null;
  let busy = false;

  function updateFields() {
    const company = form.elements.entity_type.value === 'company';
    const path = form.elements.revenue_path.value;
    const commission = path === 'commission';
    explainer.textContent = pathHelp[path];
    for (const [id, hidden] of [
      ['pt-individual-fields', company], ['pt-company-fields', !company],
      ['pt-payby', commission], ['pt-commission', !commission],
    ]) {
      const fieldset = document.getElementById(id);
      fieldset.hidden = hidden;
      fieldset.disabled = hidden;
    }
  }

  function editPartner(partner) {
    selected = partner?.id ?? null;
    form.reset();
    showSelectedAgreement();
    if (partner) {
      for (const name of [
        'entity_type', 'first_name', 'last_name', 'email', 'phone', 'region_id', 'revenue_path',
        'license_year_one', 'license_year_two', 'license_year_three', 'integration_share',
        'training_share', 'commission_share',
      ]) {
        if (partner[name] !== null && partner[name] !== undefined) form.elements.namedItem(name).value = partner[name];
      }
      if (partner.entity_type === 'company') form.elements.entity_name.value = partner.first_name;
    }
    document.getElementById('pt-heading-label').textContent = partner ? 'Edit Partner' : 'Create Partner';
    submit.textContent = partner ? 'Save changes' : 'Create Partner';
    cancel.hidden = !partner;
    const current = document.getElementById('pt-agreement-current');
    current.hidden = !partner?.agreement_name;
    current.textContent = partner?.agreement_name ? `Current agreement: ${partner.agreement_name}` : '';
    updateFields();
    if (partner) form.scrollIntoView({block: 'start'});
  }

  function renderPartners(partners) {
    table.replaceChildren();
    for (const [index, partner] of partners.entries()) {
      const row = table.insertRow();
      const name = `${partner.first_name} ${partner.last_name}`.trim();
      let terms = 'Not set';
      if (partner.revenue_path === 'commission') terms = `${partner.commission_share}% flat commission`;
      else if (partner.revenue_path) terms = `${partner.license_year_one}% Y1 · ${partner.license_year_two}% Y2 · ${partner.license_year_three}% Y3+ · ${partner.integration_share}% integration · ${partner.training_share}% training`;
      row.insertCell().textContent = index + 1;
      const nameLabel = document.createElement('strong');
      nameLabel.textContent = name;
      row.insertCell().append(nameLabel);
      row.insertCell().textContent = partner.region_name || 'Not set';
      const path = document.createElement('span');
      path.textContent = pathNames[partner.revenue_path] || 'Not set';
      if (pathNames[partner.revenue_path]) path.className = 'path-badge ' + partner.revenue_path;
      row.insertCell().append(path);
      row.insertCell().textContent = terms;
      const agreement = row.insertCell();
      if (partner.agreement_url) {
        const link = document.createElement('a');
        link.href = partner.agreement_url;
        link.textContent = partner.agreement_name;
        agreement.append(link);
      } else {
        agreement.textContent = 'None';
      }
      const actions = row.insertCell();
      const edit = document.createElement('button');
      edit.type = 'button';
      edit.className = 'ra-mini';
      edit.textContent = String.fromCodePoint(0x270E);
      edit.setAttribute('aria-label', 'Edit ' + name);
      edit.addEventListener('click', () => editPartner(partner));
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'ra-mini danger';
      remove.textContent = String.fromCodePoint(0x1F5D1);
      remove.setAttribute('aria-label', 'Delete ' + name);
      remove.addEventListener('click', () => {
        if (!confirm(`Delete ${name}?`)) return;
        const data = new FormData();
        data.set('action', 'delete');
        data.set('id', partner.id);
        requestPartners(data);
      });
      actions.append(edit, remove);
    }
    if (!partners.length) {
      const cell = table.insertRow().insertCell();
      cell.colSpan = 7;
      cell.textContent = 'No partners yet.';
    }
    document.getElementById('pt-count').textContent = `${partners.length} partner${partners.length === 1 ? '' : 's'}`;

    const dropdown = document.getElementById('ca-partner');
    const previous = dropdown.value;
    dropdown.replaceChildren(new Option('None', ''), ...partners.map(partner =>
      new Option(`${partner.first_name} ${partner.last_name}`.trim(), partner.id)
    ));
    dropdown.value = Array.from(dropdown.options).some(option => option.value === previous) ? previous : '';
  }

  async function requestPartners(data) {
    if (busy) return;
    busy = true;
    submit.disabled = true;
    if (data) status.textContent = 'Saving...';
    try {
      const response = await fetch(view.dataset.partnersUrl, data ? {
        method: 'POST',
        headers: {'X-CSRFToken': getAccountCSRFToken()},
        body: data,
      } : {cache: 'no-store'});
      if (response.redirected) throw new Error('Sign in again to manage partners.');
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Could not load partners.');
      renderPartners(result.partners);
      if (data && (data.get('action') !== 'delete' || selected === Number(data.get('id')))) editPartner(null);
      status.textContent = data ? (data.get('action') === 'delete' ? 'Partner deleted.' : 'Partner saved.') : '';
    } catch (error) {
      status.textContent = error instanceof SyntaxError ? 'Could not load partners.' : error.message;
      if (!data) {
        table.replaceChildren();
        const cell = table.insertRow().insertCell();
        cell.colSpan = 7;
        cell.textContent = 'Unable to load partners.';
      }
    } finally {
      busy = false;
      submit.disabled = false;
    }
  }

  function showSelectedAgreement() {
    const file = fileInput.files[0];
    fileStatus.hidden = !file;
    fileStatus.textContent = file ? file.name : '';
  }

  fileInput.addEventListener('change', showSelectedAgreement);
  dropzone.addEventListener('dragover', event => {
    event.preventDefault();
    dropzone.classList.add('dragover');
  });
  dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
  dropzone.addEventListener('drop', event => {
    event.preventDefault();
    dropzone.classList.remove('dragover');
    const files = event.dataTransfer.files;
    if (files.length !== 1) {
      fileStatus.hidden = false;
      fileStatus.textContent = 'Choose one agreement.';
      return;
    }
    fileInput.files = files;
    showSelectedAgreement();
  });
  form.addEventListener('change', updateFields);
  form.addEventListener('submit', event => {
    event.preventDefault();
    const data = new FormData(form);
    data.set('action', selected === null ? 'create' : 'update');
    if (selected !== null) data.set('id', selected);
    requestPartners(data);
  });
  cancel.addEventListener('click', () => editPartner(null));
  new MutationObserver(() => {
    if (view.classList.contains('active')) requestPartners();
  }).observe(view, {attributes: true, attributeFilter: ['class']});
})();


// ===== Master Pricing: writes straight back into Create Account's live prices =====
// ===== Revenue Reports =====
(() => {
  const view = document.getElementById('view-revenuereports');
  const tabs = document.getElementById('rr-period-tabs');
  const status = document.getElementById('rr-status');
  const money = new Intl.NumberFormat('en-US', {style: 'currency', currency: 'USD'});
  const titles = {monthly: 'Next 6 months', quarterly: 'Next 4 quarters', annual: 'Next 3 years'};
  let report;
  let period = 'monthly';
  let busy = false;

  function renderForecast() {
    if (!report) return;
    const points = report.forecast[period];
    const chart = document.getElementById('rr-chart');
    chart.replaceChildren();
    document.getElementById('rr-chart-title').textContent = 'Upcoming license renewals · ' + titles[period];
    const maximum = Math.max(1, ...points.map(point => Number(point.amount)));
    for (const point of points) {
      const column = document.createElement('div');
      column.className = 'sc-col';
      const amount = document.createElement('span');
      amount.className = 'sc-lbl';
      amount.textContent = money.format(point.amount);
      const bar = document.createElement('div');
      bar.className = 'sc-bar';
      bar.style.height = `${Math.max(2, Number(point.amount) / maximum * 110)}px`;
      bar.setAttribute('aria-hidden', 'true');
      const label = document.createElement('span');
      label.className = 'sc-lbl';
      label.textContent = point.label;
      column.append(amount, bar, label);
      chart.append(column);
    }
  }

  function renderReport(result) {
    report = result;
    document.getElementById('rr-annual').textContent = money.format(result.summary.annual);
    document.getElementById('rr-monthly').textContent = money.format(result.summary.monthly);
    document.getElementById('rr-due').textContent = result.summary.renewing_soon;
    document.getElementById('rr-average').textContent = money.format(result.summary.average);

    const renewals = document.getElementById('rr-renewals');
    renewals.replaceChildren();
    for (const item of result.renewals) {
      const row = renewals.insertRow();
      for (const value of [item.company, item.renewal, item.days === 0 ? 'Today' : item.days, money.format(item.license)]) {
        row.insertCell().textContent = value;
      }
      const link = document.createElement('a');
      link.href = item.url;
      link.textContent = 'View account';
      row.insertCell().append(link);
    }
    if (!result.renewals.length) {
      const cell = renewals.insertRow().insertCell();
      cell.colSpan = 5;
      cell.textContent = 'No upcoming license renewals.';
    }
    document.getElementById('rr-renewal-count').textContent =
      `Showing ${result.renewals.length} of ${result.renewal_count} upcoming renewals`;

    const split = document.getElementById('rr-split');
    split.replaceChildren();
    for (const [key, label] of Object.entries({global: 'Global / Account owner', region: 'Region', partner: 'Partner', unallocated: 'Unallocated'})) {
      const row = split.insertRow();
      row.insertCell().textContent = label;
      for (const category of ['license', 'integration', 'extra']) {
        row.insertCell().textContent = money.format(result.split[key][category]);
      }
    }
    renderForecast();
  }

  async function loadReport() {
    if (busy) return;
    busy = true;
    status.textContent = 'Loading revenue report...';
    try {
      const response = await fetch(view.dataset.reportUrl, {cache: 'no-store'});
      if (!response.ok || response.redirected) throw new Error('Could not load Revenue Reports. Check your access and try again.');
      renderReport(await response.json());
      status.textContent = '';
    } catch (error) {
      status.textContent = error.message;
    } finally {
      busy = false;
    }
  }

  tabs.addEventListener('click', event => {
    const button = event.target.closest('[data-period]');
    if (!button) return;
    period = button.dataset.period;
    for (const tab of tabs.querySelectorAll('[data-period]')) {
      tab.classList.toggle('active', tab === button);
      tab.setAttribute('aria-pressed', String(tab === button));
    }
    renderForecast();
  });
  const now = new Date();
  document.getElementById('rr-export-month').value = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
  new MutationObserver(() => {
    if (view.classList.contains('active')) loadReport();
  }).observe(view, {attributes: true, attributeFilter: ['class']});
})();


// ===== Create Account: real submission, ripples into Account List / Owners / Regions =====
let accRefCounter = 358;
function parseMoney(text){ return parseInt((text||'0').replace(/[^0-9]/g,'')) || 0; }

let creatingAccount = false;


function caValue(id) {
    const el = document.getElementById(id);
    return el ? el.value.trim() : '';
}


function getAccountCSRFToken() {
    // First check Django's CSRF hidden input
    const input = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );

    if (input && input.value) {
        return input.value;
    }

    // Otherwise read Django's csrftoken cookie
    const cookies = document.cookie.split(';');

    for (const cookie of cookies) {
        const [name, ...value] = cookie.trim().split('=');

        if (name === 'csrftoken') {
            return decodeURIComponent(value.join('='));
        }
    }

    return '';
}


function collectCreateAccountData() {

    // Business
    const business = {
        company: caValue('ca-company-name'),
        company_number: caValue('ca-company-number'),
        renew_date: caValue('ca-account-renewal'),
        phone: caValue('ca-main-phone'),
        website: caValue('ca-website'),
        organization_size: caValue('ca-organization-size'),
        academy_name: caValue('ca-academy-name'),
        address: caValue('ca-address'),
        owner_id: caValue('ca-account-owner'),
        country_id: caValue('ca-country'),
        region_id: caValue('ca-region'),
        partner_id: caValue('ca-partner'),
        billing_cycle: 'yearly'
    };

    // Billing cycle
    const cycleOptions = document.querySelectorAll(
        '#view-createaccount > .scroll-col .ca-bill-toggle:not(.ca-customapp-toggle) .ca-bill-opt'
    );

    const cycles = ['yearly', 'monthly', 'free'];

    cycleOptions.forEach((el, index) => {
        if (el.classList.contains('active')) {
            business.billing_cycle = cycles[index] || 'yearly';
        }
    });

    // Brands, countries and locations
    const brands = [];

    document.querySelectorAll(
        '#ca-brands-list .ca-brand-block'
    ).forEach(brandEl => {

        const brandName = brandEl.querySelector(
            '.field-row input.field-input'
        )?.value.trim() || '';

        const customAppOptions = brandEl.querySelectorAll(
            '.ca-customapp-toggle .ca-bill-opt'
        );

        const customApp = customAppOptions.length > 1 &&
            customAppOptions[1].classList.contains('active');

        const countries = [];

        brandEl.querySelectorAll(
            '.ca-country-block'
        ).forEach(countryEl => {

            const countryName = countryEl.querySelector(
                '.ca-country-name'
            )?.value.trim() || '';

            const locations = [];

            countryEl.querySelectorAll(
                '.ca-loc-item'
            ).forEach(locEl => {

                locations.push({
                    name: locEl.querySelector(
                        '.ca-loc-name'
                    )?.value.trim() || '',
                    active: locEl.dataset.status !== 'inactive',
                    number_of_users: locEl.querySelector('.ca-location-users')?.value || 0,
                    timezone: locEl.querySelector('.ca-location-timezone')?.value.trim() || 'UTC',
                    renew_date: locEl.querySelector('.ca-location-renewal')?.value || ''
                });

            });

            countries.push({
                name: countryName,
                locations: locations
            });

        });

        brands.push({
            name: brandName,
            custom_app: customApp,
            active: brandEl.querySelector('.ca-brand-status')?.value !== 'inactive',
            renew_date: brandEl.querySelector('.ca-brand-renewal')?.value || '',
            feature_ids: Array.from(brandEl.querySelector('.ca-brand-features')?.selectedOptions || [], option => option.value),
            countries: countries
        });

    });

    // Selected packages
    function getSelectedPackages(group) {
        return Array.from(
            document.querySelectorAll(
                `.ca-radio-row[data-group="${group}"].checked`
            )
        ).map(el => Number(el.dataset.packageId))
         .filter(id => Number.isInteger(id) && id > 0);
    }

    // Revenue split
    const revenueSplit = {};

    const splitNames = [
        'license',
        'integration',
        'extra'
    ];

    document.querySelectorAll(
        '#view-createaccount .ca-split-row'
    ).forEach((row, index) => {

        const name = splitNames[index];
        if (!name) return;

        const inputs = row.querySelectorAll(
            '.ca-split-input'
        );

        revenueSplit[name] = {
            global: Number(inputs[0]?.value || 0),
            region: Number(inputs[1]?.value || 0),
            partner: Number(inputs[2]?.value || 0)
        };

    });

    // Administrator
    const administrator = {
        first_name: caValue('ca-admin-first'),
        last_name: caValue('ca-admin-last'),
        email: caValue('ca-admin-email'),
        phone: caValue('ca-admin-phone'),
        dob: caValue('ca-admin-dob'),
        gender: caValue('ca-admin-gender')
    };

    // Complimentary account
    const complimentary = {
        enabled: document.getElementById('ca-comp')?.checked || false,
        authorized_by: caValue('ca-authorized-by'),
        reason: caValue('ca-comp-reason')
    };

    return {
        business: business,
        brands: brands,
        revenue_split: revenueSplit,
        packages: {
            integrations: getSelectedPackages('integration'),
            video: getSelectedPackages('video'),
            live: getSelectedPackages('live')
        },
        administrator: administrator,
        complimentary: complimentary,
        contact: {
            first_name: caValue('ca-poc-first'),
            last_name: caValue('ca-poc-last'),
            phone: caValue('ca-poc-phone'),
            email: caValue('ca-poc-email'),
            role: caValue('ca-poc-role')
        }
    };
}


async function submitCreateAccount() {
    if (creatingAccount) return;

    const payload = collectCreateAccountData();

    if (!payload.business.company) {
        alert('Please enter the company name.');
        return;
    }

    if (!payload.business.address) {
        alert('Please enter the business address.');
        return;
    }

    if (!payload.brands.length) {
        alert('Please add at least one brand.');
        return;
    }

    creatingAccount = true;

    const button = document.querySelector(
        '#view-createaccount button[onclick="submitCreateAccount()"]'
    );

    if (button) {
        button.disabled = true;
        button.textContent = 'Creating Account...';
    }

    try {
        const response = await fetch(
            '/accounts/create/',
            {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'X-CSRFToken': getAccountCSRFToken()
                },
                body: JSON.stringify(payload)
            }
        );

        const result = await response.json();

        if (!response.ok || !result.status) {
            throw new Error(
                result.message || 'Unable to create account.'
            );
        }

        const note = document.getElementById('ca-created-note');
        const resend = document.getElementById('ca-resend-admin-invite');
        note.textContent = result.message;
        if (result.invitation_sent) {
            alert(result.message);
            switchViewByName('accountlist');
        } else {
            resend.hidden = false;
            resend.onclick = async () => {
                resend.disabled = true;
                try {
                    const response = await fetch(result.resend_invitation_url, {
                        method: 'POST',
                        headers: {
                            'Accept': 'application/json',
                            'X-CSRFToken': getAccountCSRFToken(),
                        },
                    });
                    const invitation = await response.json();
                    note.textContent = invitation.message;
                    if (response.ok) {
                        resend.hidden = true;
                        if (button) button.disabled = false;
                    }
                } catch {
                    note.textContent = 'The invitation could not be sent. Try again.';
                } finally {
                    resend.disabled = false;
                }
            };
        }

    } catch (error) {
        console.error('Create Account:', error);
        alert(error.message);

    } finally {
        creatingAccount = false;

        if (button) {
            button.disabled = !document.getElementById('ca-resend-admin-invite').hidden;
            button.textContent = 'Create Company Account';
        }
    }
}


function recomputeMasterAnnuals(){
  const discountEl = document.getElementById('mp-discount');
  const discount = discountEl ? (parseFloat(discountEl.value) || 0) : 0;
  ['primary','other','customApp'].forEach(key=>{
    const monthlyEl = document.getElementById('mp-' + key.toLowerCase());
    if(!monthlyEl) return;
    const monthly = parseFloat(monthlyEl.value) || 0;
    const fullYear = monthly * 12;
    const annual = Math.round(fullYear * (1 - discount / 100) * 100) / 100;
    const savings = Math.round((fullYear - annual) * 100) / 100;
    const annualEl = document.getElementById('mp-annual-'+key);
    const saveEl = document.getElementById('mp-save-'+key);
    if(annualEl) annualEl.textContent = '$'+annual.toLocaleString()+'/yr';
    if(saveEl) saveEl.textContent = savings > 0 ? 'saves $'+savings.toLocaleString() : '—';
  });
}
recomputeMasterAnnuals();

// ===== Offer Templates: shared rendering engine + AI generation from live data =====
function getSelectedOfferLines(group){
  const checked = document.querySelectorAll(`.ca-radio-row[data-group="${group}"].checked`);
  return Array.from(checked).map(row=>({
    label: row.querySelector('.ca-opt-label')?.textContent || group,
    price: row.querySelector('.ca-opt-price')?.textContent || '$0'
  }));
}
let currentOfferDraft = null;
function renderOfferDocument(){
  const d = currentOfferDraft;
  if(!d) return;
  document.getElementById('od-modal-title').textContent = d.type === 'platform' ? 'Platform Offer' : 'Training Proposal';
  document.getElementById('od-offer-num').textContent = d.offerNum;
  document.getElementById('od-date').textContent = d.date;
  document.getElementById('od-company').textContent = d.company;
  document.getElementById('od-contact').textContent = d.contactName || 'Point of contact TBD';
  document.getElementById('od-firstname').textContent = d.contactFirstName || 'there';
  document.getElementById('od-opening-text').textContent = d.openingText;
  document.getElementById('od-section-title').textContent = d.sectionTitle;
  document.getElementById('od-owner').textContent = d.owner;

  const includeCredibility = document.getElementById('od-include-credibility')?.checked;
  document.getElementById('od-credibility-text').style.display = includeCredibility ? 'block' : 'none';

  document.getElementById('od-program-list').innerHTML = d.programs.map(p=>
    `<div class="offer-program-block"><b>${p.title}</b> <span>${p.meta}</span><p>${p.description}</p></div>`
  ).join('');

  document.getElementById('od-lines').innerHTML = d.lines.map(l=>
    `<div class="offer-line"><span>${l.label}</span><span>${l.price}</span></div>`
  ).join('');
  document.getElementById('od-total').textContent = d.total;
  document.getElementById('od-payment-terms').textContent = d.paymentTerms;
  document.getElementById('od-cancellation-terms').textContent = d.cancellationTerms;

  document.getElementById('modal-offerletter').classList.add('open');
}
function aiDraftOpening(){
  if(!currentOfferDraft) return;
  const d = currentOfferDraft;
  const openers = [
    `It was great connecting with you about ${d.company}. Based on what you've shared, we've put together something we think will genuinely move the needle for your team.`,
    `Thank you for reaching out — it's clear ${d.company} is ready to invest in your people, and that's exactly the kind of partner we love working with.`,
    `Following our conversation, I wanted to put together something tailored specifically to what ${d.company} needs right now — not a generic package, the right mix for you.`
  ];
  d._openIdx = ((d._openIdx||0)+1) % openers.length;
  d.openingText = openers[d._openIdx];
  document.getElementById('od-opening-input').value = d.openingText;
  renderOfferDocument();
}
document.getElementById('od-opening-input')?.addEventListener('input', e=>{
  if(currentOfferDraft){ currentOfferDraft.openingText = e.target.value; document.getElementById('od-opening-text').textContent = e.target.value; }
});
function generateOfferWithAI(){
  const note = document.getElementById('offer-generating-note');
  if(note) note.style.display = 'inline';
  setTimeout(()=>{
    if(note) note.style.display = 'none';
    buildAndShowOffer();
  }, 1600);
}
function buildAndShowOffer(){
  offerCounter++;
  const offerNum = 'OFR-'+offerCounter;
  const company = document.getElementById('ca-company-name')?.value.trim() || 'Prospective Customer';
  const first = document.getElementById('ca-poc-first')?.value.trim() || '';
  const last = document.getElementById('ca-poc-last')?.value.trim() || '';
  const email = document.getElementById('ca-poc-email')?.value.trim() || '—';
  const dateStr = new Date().toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});

  const brandCount = document.getElementById('ca-sum-brand-count')?.textContent || '—';
  const licenseAmt = document.getElementById('ca-sum-license')?.textContent || '$0';
  const cycle = document.getElementById('ca-sum-cycle')?.textContent || 'Annual';
  const lines = [{ label:`DONE Academy License — ${brandCount} brands/locations (${cycle})`, price:licenseAmt }];
  const programs = [{ title:'Your DONE Academy', meta:cycle, description:`Your own branded online academy — web, iOS, and Android — covering ${brandCount} brands and locations, with orientation, job training, quizzes, and certification built in from day one.` }];
  const integrationLines = getSelectedOfferLines('integration');
  integrationLines.forEach(integration=>{ lines.push({label:`Integration — ${integration.label}`, price:integration.price}); programs.push({title:'Integration — '+integration.label, meta:'One-time', description:'We handle the setup so your team is live and confident from the first week, not months in.'}); });
  const videoLines = getSelectedOfferLines('video');
  videoLines.forEach(video=>{ lines.push({label:`Video Creation — ${video.label}`, price:video.price}); programs.push({title:'Video Creation — '+video.label, meta:'One-time', description:'Professionally shot and edited video content, built specifically around your team and your standards.'}); });
  const liveLines = getSelectedOfferLines('live');
  liveLines.forEach(live=>{ lines.push({label:`Live Training — ${live.label}`, price:live.price}); programs.push({title:'Live Training — '+live.label, meta:'Delivered live', description:'A live session delivered by our team, designed to turn platform content into real behaviour change on the floor.'}); });

  currentOfferDraft = {
    offerNum, date: dateStr, company,
    contactName: (first || last) ? `${first} ${last}`.trim() : 'Point of contact TBD',
    contactFirstName: first || 'there', contactEmail: email, owner: CURRENT_USER.name,
    type: 'platform', sectionTitle: 'Your DONE Academy',
    openingText: `It was great connecting with you about ${company}. Based on what you've shared, we've put together something we think will genuinely move the needle for your team.`,
    programs, lines, total: document.getElementById('ca-sum-total')?.textContent || '$0',
    paymentTerms: document.getElementById('lh-payment-terms')?.value || '50% due on confirmation, 50% due on completion. Invoiced in USD.',
    cancellationTerms: document.getElementById('lh-cancellation-terms')?.value || 'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer is valid for 14 days from the date above.'
  };
  document.getElementById('od-opening-input').value = currentOfferDraft.openingText;
  document.getElementById('od-action-btn').style.display = 'block';
  renderOfferDocument();
}
function closeOfferLetter(){ document.getElementById('modal-offerletter').classList.remove('open'); }
document.getElementById('modal-offerletter')?.addEventListener('click', e=>{ if(e.target.id==='modal-offerletter') closeOfferLetter(); });
function viewOffer(index){
  const o = OFFERS_LIBRARY[index];
  if(!o) return;
  if(o.draft){
    currentOfferDraft = o.draft;
    document.getElementById('od-include-credibility').checked = o.draft.includeCredibility !== false;
    document.getElementById('od-opening-input').value = o.draft.openingText;
    document.getElementById('od-action-btn').style.display = 'none';
    renderOfferDocument();
  } else {
    currentOfferDraft = {
      offerNum:o.num, date:o.date, company:o.company, contactName:'—', contactFirstName:'there', owner:CURRENT_USER.name,
      type:'platform', sectionTitle:'What You Get',
      openingText: `Here's a record of what was offered to ${o.company}.`,
      programs: [{title:'Offer summary', meta:o.status, description:'Full itemized content wasn\'t captured for this earlier record — only the summary is available.'}],
      lines: [{label:'Total offered', price:o.amount}], total:o.amount,
      paymentTerms:'50% due on confirmation, 50% due on completion.', cancellationTerms:'This offer was valid for 14 days from the date above.'
    };
    document.getElementById('od-include-credibility').checked = true;
    document.getElementById('od-opening-input').value = currentOfferDraft.openingText;
    document.getElementById('od-action-btn').style.display = 'none';
    renderOfferDocument();
  }
}
function sendOffer(){
  if(!currentOfferDraft) return;
  const o = currentOfferDraft;
  o.includeCredibility = document.getElementById('od-include-credibility')?.checked !== false;
  const validUntilDate = new Date(); validUntilDate.setDate(validUntilDate.getDate()+14);
  const validStr = validUntilDate.toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
  const offerIndex = OFFERS_LIBRARY.length;
  OFFERS_LIBRARY.unshift({ num:o.offerNum, company:o.company, date:o.date, amount:o.total, status:'Pending', validUntil:validStr, prospectId:o.prospectId||null, draft:o });
  const tbody = document.getElementById('offers-table-body');
  if(tbody){
    const row = document.createElement('tr');
    row.innerHTML = `<td><b>${o.offerNum}</b></td><td>${o.company}</td><td>${o.date}</td><td>${o.total}</td><td><span class="prod-pill mid">Pending</span></td><td>${validStr}</td><td><div class="row-actions"><div class="ra-mini" onclick="viewOffer(0)">👁</div></div></td>`;
    tbody.prepend(row);
    // every existing row's viewOffer(index) shifts by one now that we've prepended — refresh all rows' handlers
    Array.from(tbody.children).forEach((tr,i)=>{
      const eye = tr.querySelector('.ra-mini');
      if(eye) eye.setAttribute('onclick', `viewOffer(${i})`);
    });
  }
  const countEl = document.getElementById('of-total-count');
  if(countEl) countEl.textContent = OFFERS_LIBRARY.length;
  if(o.prospectId && PROSPECTS_STATE[o.prospectId]){
    const p = PROSPECTS_STATE[o.prospectId];
    p.activity.unshift({ ts: nowStamp(), by: CURRENT_USER.name, type:'system', text: `Offer ${o.offerNum} sent — ${o.total}, valid until ${validStr}.` });
    if(pdCurrentId === o.prospectId) renderProspectActivity(p);
  }
  closeOfferLetter();
  alert(`${o.offerNum} sent to ${o.company} — valid until ${validStr}.`);
  currentOfferDraft = null;
}

// ===== Training Library =====
let pgCurrentId = null;
let tlCurrentFilter = 'all';
let tlLinkedCount = 0;
// ===== Offer Builder: pick programs, AI-suggest, generate =====
function jumpToOfferBuilder(){
  if(!pdCurrentId) return;
  const targetId = pdCurrentId;
  closeProspectDetail();
  switchViewByName('offertemplates');
  const trainingOpt = document.querySelector('#ob-type-row .role-opt[data-type="training"]');
  if(trainingOpt) setOfferBuilderType(trainingOpt, 'training');
  const select = document.getElementById('ob-prospect-select');
  if(select) select.value = targetId;
  updateOfferBuilderPreview();
}
function populateOfferBuilderDropdowns(){
  const select = document.getElementById('ob-prospect-select');
  if(select){
    select.innerHTML = '<option value="">— Select a prospect —</option>' + Object.keys(PROSPECTS_STATE).map(id=>{
      const p = PROSPECTS_STATE[id];
      return `<option value="${id}">${p.name} — ${p.company}</option>`;
    }).join('');
  }
  const grid = document.getElementById('ob-program-grid');
  if(grid){
    grid.innerHTML = PROGRAM_LIBRARY.map(p=>{
      const priceLabel = p.free ? 'Free' : '$'+p.price.toLocaleString();
      return `<label class="ob-program-item"><input type="checkbox" class="ob-program-check" value="${p.id}" onchange="updateOfferBuilderPreview()"><div class="ob-program-item-text"><b>${p.title}</b><span>${p.duration} · ${priceLabel}</span></div></label>`;
    }).join('');
  }
}
function setOfferBuilderType(el, type){
  document.querySelectorAll('#ob-type-row .role-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('ob-platform-note').style.display = type==='platform' ? 'block' : 'none';
  document.getElementById('ob-training-builder').style.display = type==='platform' ? 'none' : 'block';
}
function updateOfferBuilderPreview(){
  const checked = Array.from(document.querySelectorAll('.ob-program-check:checked'));
  const linesEl = document.getElementById('ob-preview-lines');
  const totalEl = document.getElementById('ob-preview-total');
  if(!linesEl || !totalEl) return;
  if(!checked.length){ linesEl.textContent = 'No programs selected yet.'; totalEl.textContent = '$0'; return; }
  let total = 0;
  linesEl.innerHTML = checked.map(c=>{
    const p = PROGRAM_LIBRARY.find(x=>x.id===c.value);
    if(!p) return '';
    total += p.price;
    return `${p.title} — ${p.free?'Free':'$'+p.price.toLocaleString()}`;
  }).join('<br>');
  totalEl.textContent = '$'+total.toLocaleString();
}
function aiSuggestPrograms(){
  const prospectId = document.getElementById('ob-prospect-select').value;
  const p = PROSPECTS_STATE[prospectId];
  if(!p){ alert('Pick a prospect first so AI has something to read.'); return; }
  const text = (p.activity.map(a=>a.text).join(' ') + ' ' + p.company).toLowerCase();
  const scored = PROGRAM_LIBRARY.map(prog=>{
    const keywords = (prog.title+' '+prog.topics+' '+prog.outcome).toLowerCase().split(/\W+/);
    let score = 0;
    keywords.forEach(k=>{ if(k.length>4 && text.includes(k)) score++; });
    return { prog, score };
  }).sort((a,b)=>b.score-a.score);
  const picks = scored.filter(s=>s.score>0).slice(0,3).map(s=>s.prog.id);
  const finalPicks = picks.length ? picks : ['pr8','pr5','pr2'];
  document.querySelectorAll('.ob-program-check').forEach(c=>{ c.checked = finalPicks.includes(c.value); });
  updateOfferBuilderPreview();
  alert(`✨ AI suggested ${finalPicks.length} programs based on ${p.name}'s notes and activity.`);
}
function generateTrainingOffer(){
  const checked = Array.from(document.querySelectorAll('.ob-program-check:checked'));
  if(!checked.length){ alert('Select at least one program.'); return; }
  const prospectId = document.getElementById('ob-prospect-select').value;
  const p = PROSPECTS_STATE[prospectId];
  offerCounter++;
  const offerNum = 'OFR-'+offerCounter;
  const dateStr = new Date().toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
  const company = p ? p.company : 'Prospective Customer';
  const firstName = p ? p.name.split(' ')[0] : 'there';

  let total = 0;
  const lines = [];
  const programs = [];
  checked.forEach(c=>{
    const prog = PROGRAM_LIBRARY.find(x=>x.id===c.value);
    if(!prog) return;
    total += prog.price;
    lines.push({ label:`${prog.title} — ${prog.duration}`, price: prog.free ? 'Free' : '$'+prog.price.toLocaleString() });
    programs.push({ title: prog.title, meta: `${prog.duration} · ${prog.audience}`, description: `${prog.blurb} ${prog.outcome}` });
  });

  currentOfferDraft = {
    offerNum, date: dateStr, company,
    contactName: p ? p.name : 'Point of contact TBD', contactFirstName: firstName, contactEmail: p ? p.email : '—',
    owner: CURRENT_USER.name, type: 'training', sectionTitle: 'Training Package — What You Get',
    openingText: `Thank you for reaching out — it's clear ${company} is ready to invest in your people, and we've put together the right mix based on what you're looking for.`,
    programs, lines, total: '$'+total.toLocaleString(), prospectId: prospectId || null,
    paymentTerms: document.getElementById('lh-payment-terms')?.value || '50% due on confirmation, 50% due on completion. Invoiced in USD.',
    cancellationTerms: document.getElementById('lh-cancellation-terms')?.value || 'If cancelled by the client, the confirmation deposit is non-refundable. If cancelled by DONE prior to delivery, full refund. This offer is valid for 14 days from the date above.'
  };
  document.getElementById('od-opening-input').value = currentOfferDraft.openingText;
  document.getElementById('od-action-btn').style.display = 'block';
  renderOfferDocument();
}
function saveLetterhead(){
  const note = document.getElementById('lh-saved-note');
  note.style.display = 'inline';
  setTimeout(()=> note.style.display='none', 2500);
}
function handleLetterheadLogo(e){
  const file = e.target.files[0];
  const preview = document.getElementById('lh-logo-preview');
  if(!file) return;
  const url = URL.createObjectURL(file);
  preview.innerHTML = `<div class="upload-thumb" style="width:70px; height:70px; margin-top:8px;"><img src="${url}"><div class="upload-thumb-remove" onclick="document.getElementById('lh-logo-preview').innerHTML=''">✕</div></div>`;
}
populateOfferBuilderDropdowns();

function renderTrainingLibrary(){
  const grid = document.getElementById('tl-grid');
  if(!grid) return;
  const list = tlCurrentFilter === 'all' ? PROGRAM_LIBRARY : PROGRAM_LIBRARY.filter(p=>p.cat===tlCurrentFilter);
  grid.innerHTML = list.map(p=>{
    const priceLabel = p.free ? 'Free' : '$'+p.price.toLocaleString();
    const spaceLabel = p.space==='feed' ? '📣 My Feed' : (p.space==='advanced' ? '🎓 Advanced' : '💻 Online');
    return `<div class="tl-card" onclick="openProgramDetail('${p.id}')">
      <div class="tl-card-top"><b>${p.title}</b><span class="tl-cat-badge ${p.cat}">${p.cat}</span></div>
      <span class="tl-card-duration">${p.duration}</span>
      <p class="tl-card-blurb">${p.blurb}</p>
      <div class="tl-card-foot">
        <span class="tl-price ${p.free?'free':''}">${priceLabel}</span>
        ${p.linkedPricing ? '<span class="tl-linked-tag">💰 Master Pricing</span>' : `<span class="tl-space-tag">${spaceLabel}</span>`}
      </div>
    </div>`;
  }).join('');
}
function filterTrainingLibrary(el, cat){
  document.querySelectorAll('#tl-cat-tabs .ptab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  tlCurrentFilter = cat;
  renderTrainingLibrary();
}
function openProgramDetail(id){
  const p = PROGRAM_LIBRARY.find(x=>x.id===id);
  if(!p) return;
  pgCurrentId = id;
  document.getElementById('pg-title').textContent = p.title;
  document.getElementById('pg-duration').textContent = p.duration;
  document.getElementById('pg-trainer').textContent = p.trainer;
  document.getElementById('pg-price').textContent = p.free ? 'Free' : '$'+p.price.toLocaleString();
  document.getElementById('pg-audience').textContent = p.audience;
  document.getElementById('pg-topics').textContent = p.topics;
  document.getElementById('pg-outcome').textContent = p.outcome;
  document.getElementById('pg-blurb').textContent = p.blurb;
  document.getElementById('pg-space').value = p.space;
  document.getElementById('pg-attachments').innerHTML = '';
  document.getElementById('pg-linked-note').style.display = 'none';
  document.getElementById('pg-publish-note').style.display = 'none';
  document.getElementById('pg-link-date').value = '';
  document.getElementById('pg-link-time').value = '';
  document.getElementById('modal-programdetail').classList.add('open');
}
function closeProgramDetail(){ document.getElementById('modal-programdetail').classList.remove('open'); }
document.getElementById('modal-programdetail')?.addEventListener('click', e=>{ if(e.target.id==='modal-programdetail') closeProgramDetail(); });
function updateProgramField(field, value){
  if(!pgCurrentId) return;
  const p = PROGRAM_LIBRARY.find(x=>x.id===pgCurrentId);
  if(p){ p[field] = value; renderTrainingLibrary(); }
}
function regenerateBlurb(){
  if(!pgCurrentId) return;
  const p = PROGRAM_LIBRARY.find(x=>x.id===pgCurrentId);
  if(!p) return;
  const shortAudience = (p.audience.split('—')[0] || p.audience).split(',')[0].trim().toLowerCase();
  const outcomeLower = p.outcome.charAt(0).toLowerCase() + p.outcome.slice(1);
  const variants = [ p.blurb, `In short: ${p.outcome}`, `Built for ${shortAudience} — ${outcomeLower}` ];
  p._blurbIndex = ((p._blurbIndex||0) + 1) % variants.length;
  document.getElementById('pg-blurb').textContent = variants[p._blurbIndex];
}
function handleProgramAttachment(e){
  const container = document.getElementById('pg-attachments');
  Array.from(e.target.files).forEach(file=>{
    const chip = document.createElement('span');
    chip.className = 'pg-attachment-chip';
    chip.textContent = '📎 '+file.name;
    container.appendChild(chip);
  });
}
function linkProgramToSession(){
  const date = document.getElementById('pg-link-date').value;
  const time = document.getElementById('pg-link-time').value;
  if(!date || !time){ alert('Pick a date and time to link this session.'); return; }
  const note = document.getElementById('pg-linked-note');
  note.style.display = 'block';
  note.textContent = `✓ Linked — live on ${date} at ${time}. This now shows a "Reserve Your Spot" button wherever the program is offered.`;
  tlLinkedCount++;
  const countEl = document.getElementById('tl-linked-sessions');
  if(countEl) countEl.textContent = tlLinkedCount;
}
function publishProgram(){
  if(!pgCurrentId) return;
  const p = PROGRAM_LIBRARY.find(x=>x.id===pgCurrentId);
  if(!p) return;
  const note = document.getElementById('pg-publish-note');
  note.style.display = 'block';
  if(p.free){
    note.textContent = `✓ Live — "${p.title}" is now pushed to every customer's My Feed as a free drop.`;
  } else {
    const space = p.space === 'advanced' ? 'Advanced Training' : 'Online Training';
    note.textContent = `✓ Live — "${p.title}" now appears in ${space} for the right user type, purchasable online at $${p.price.toLocaleString()}.`;
  }
}
renderTrainingLibrary();

async function saveMasterPricing() {
  const page = document.getElementById('view-masterpricing');
  const note = document.getElementById('mp-saved-note');
  const button = page.querySelector('button[onclick="saveMasterPricing()"]');
  const invalid = Array.from(page.querySelectorAll('input[type="number"]')).find(input =>
    !input.value || !input.checkValidity()
  );
  if (invalid) {
    note.textContent = 'Enter a valid nonnegative price or discount.';
    invalid.focus();
    return;
  }

  const payload = {
    rates: {
      primary: caValue('mp-primary'), other: caValue('mp-other'),
      custom_app: caValue('mp-customapp'), annual_discount: caValue('mp-discount'),
    },
    integrations: {}, extras: {},
  };
  for (const input of page.querySelectorAll('[data-pricing-group]')) {
    payload[input.dataset.pricingGroup][input.dataset.packageId] = input.value;
  }

  button.disabled = true;
  note.textContent = 'Saving prices...';
  try {
    const response = await fetch(page.dataset.saveUrl, {
      method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': getAccountCSRFToken()},
      body: JSON.stringify(payload),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Could not save prices.');

    CA_RATES.primary = result.rates.primary;
    CA_RATES.other = result.rates.other;
    CA_RATES.customApp = result.rates.custom_app;
    CA_RATES.annualDiscount = result.rates.annual_discount;
    for (const row of document.querySelectorAll('#view-createaccount [data-package-id]')) {
      const group = row.dataset.group === 'integration' ? result.integrations : result.extras;
      const price = group[row.dataset.packageId];
      if (price !== undefined) {
        row.dataset.value = price;
        row.querySelector('.ca-opt-price').textContent = '$' + Number(price).toLocaleString();
      }
    }
    refreshAccountPriceLabels();
    for (const group of ['integration', 'video', 'live']) recomputeOptionalGroup(group);
    recomputeMasterAnnuals();
    note.textContent = 'Master prices saved.';
  } catch (error) {
    note.textContent = error instanceof SyntaxError ? 'Could not save prices. Check your sign-in and try again.' : error.message;
  } finally {
    button.disabled = false;
  }
}

function refreshAccountPriceLabels() {
  const discount = document.getElementById('ca-annual-discount-label');
  if (discount) {
    discount.hidden = CA_RATES.annualDiscount === 0;
    discount.textContent = 'save ' + CA_RATES.annualDiscount.toLocaleString() + '%';
  }
  document.querySelectorAll('#view-createaccount .ca-add-location .ca-price-tag').forEach(tag => {
    tag.textContent = '$' + CA_RATES.other + '/mo each';
  });
  document.querySelectorAll('#view-createaccount .field-label .ca-price-tag').forEach(tag => {
    if (tag.closest('.field-label').textContent.includes('Custom App')) {
      tag.textContent = '$' + CA_RATES.customApp + '/mo';
    }
  });
}


function showAccTab(el, name){
  el.closest('.status-tabs').querySelectorAll('.stab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  document.querySelectorAll('.acc-tab-panel').forEach(p=>p.style.display='none');
  document.getElementById('acc-tab-'+name).style.display='block';
}

// ===== Create Account =====
const savedAccountPricing = JSON.parse(document.getElementById('account-pricing-data')?.textContent || '{}') || {};
const CA_RATES = {
  primary: savedAccountPricing.primary ?? 159,
  other: savedAccountPricing.other ?? 39,
  customApp: savedAccountPricing.custom_app ?? 59,
  annualDiscount: savedAccountPricing.annual_discount ?? 18,
};
const caOptionalSelections = { integration: null, video: null, live: null };
let caBillCycle = 'yearly';

// ===== Manual Price Override — Super Admin only, per-account =====
// Declared here, ahead of updateCASummary()'s first call below, so getEffectivePrice() never runs before PRICE_OVERRIDES exists.
const CURRENT_USER = { name: 'Raj Chouhan', role: 'Super Admin' }; // simulates the logged-in Master Admin user
let PRICE_OVERRIDES = {}; // key -> {price, by, date, reason}
const OVERRIDE_ITEM_LABELS = {
  primary:'License — Primary Location', other:'License — Other Location', customApp:'License — Custom App',
  integrationVideo:'Integration by video', integrationLive:'Integration live', readyLaunch:'Ready to launch',
  orientationVideos:'Orientation videos', generalProgram:'General program videos', productList:'Product list',
  trainTrainer:'Train the Trainer', mgmtDev:'Management Development Program', futureLeaders:'Future Leaders Program'
};
const OVERRIDE_ITEM_ROW = {
  integrationVideo:'ca-opt-integrationVideo', integrationLive:'ca-opt-integrationLive', readyLaunch:'ca-opt-readyLaunch',
  orientationVideos:'ca-opt-orientationVideos', generalProgram:'ca-opt-generalProgram', productList:'ca-opt-productList',
  trainTrainer:'ca-opt-trainTrainer', mgmtDev:'ca-opt-mgmtDev', futureLeaders:'ca-opt-futureLeaders'
};
const OVERRIDE_ITEM_GROUP = {
  integrationVideo:'integration', integrationLive:'integration', readyLaunch:'integration',
  orientationVideos:'video', generalProgram:'video', productList:'video',
  trainTrainer:'live', mgmtDev:'live', futureLeaders:'live'
};
function getEffectivePrice(key, basePrice){
  return PRICE_OVERRIDES[key] ? PRICE_OVERRIDES[key].price : basePrice;
}
function initOverrideGate(){
  const isSuperAdmin = CURRENT_USER.role === 'Super Admin';
  const formEl = document.getElementById('override-form-wrap'), noteEl = document.getElementById('override-locked-note');
  if(!formEl) return;
  formEl.style.display = isSuperAdmin ? 'block' : 'none';
  noteEl.style.display = isSuperAdmin ? 'none' : 'block';
  document.getElementById('ov-current-role').textContent = CURRENT_USER.role;
}
function applyPriceOverride(){
  if(CURRENT_USER.role !== 'Super Admin'){ alert('Only Super Admin can apply a price override.'); return; }
  const key = document.getElementById('ov-item').value;
  const price = parseInt(document.getElementById('ov-price').value);
  const reason = document.getElementById('ov-reason').value.trim();
  if(!price || price < 0){ alert('Enter a valid price.'); return; }
  if(!reason){ alert('A reason is required for every override.'); return; }
  const now = new Date();
  PRICE_OVERRIDES[key] = { price, by: CURRENT_USER.name, date: now.toLocaleString('en-GB',{day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}), reason };
  const rowId = OVERRIDE_ITEM_ROW[key];
  if(rowId){
    const row = document.getElementById(rowId);
    if(row){
      row.querySelector('.ca-opt-price').textContent = '$'+price.toLocaleString();
      recomputeOptionalGroup(OVERRIDE_ITEM_GROUP[key]);
    }
  }
  renderOverrideLog();
  updateCASummary();
  document.getElementById('ov-price').value = ''; document.getElementById('ov-reason').value = '';
}
function revertOverride(key){
  delete PRICE_OVERRIDES[key];
  const rowId = OVERRIDE_ITEM_ROW[key];
  if(rowId){
    const row = document.getElementById(rowId);
    if(row){
      const base = parseInt(row.dataset.value);
      row.querySelector('.ca-opt-price').textContent = '$'+base.toLocaleString();
      recomputeOptionalGroup(OVERRIDE_ITEM_GROUP[key]);
    }
  }
  renderOverrideLog();
  updateCASummary();
}
function renderOverrideLog(){
  const log = document.getElementById('override-log');
  const keys = Object.keys(PRICE_OVERRIDES);
  if(!keys.length){ log.innerHTML = ''; return; }
  log.innerHTML = '<span class="field-label">Active overrides on this account</span>' + keys.map(k=>{
    const o = PRICE_OVERRIDES[k];
    return `<div class="override-entry"><div class="oe-main"><b>${OVERRIDE_ITEM_LABELS[k]||k}</b> → <span class="oe-price">$${o.price.toLocaleString()}</span><div class="oe-meta">By ${o.by} · ${o.date}</div><div class="oe-reason">"${o.reason}"</div></div><span class="oe-revert" onclick="revertOverride('${k}')">Revert</span></div>`;
  }).join('');
}

// ===== Billing & Payments (Account List) =====
document.getElementById('bl-cardnum')?.addEventListener('input', e=>{
  let v = e.target.value.replace(/\D/g,'').slice(0,16);
  e.target.value = v.replace(/(.{4})/g,'$1 ').trim();
});
let paymentInvoiceCounter = 4456100712;
function renderPaymentHistory(account){
  const tbody = document.getElementById('payment-history-body');
  if(!tbody) return;
  const rows = PAYMENT_HISTORY[account] || [];
  if(!rows.length){
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; color:var(--ink-400); padding:20px;">No payment history yet for ${account}.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map(r=>
    `<tr><td>${r.inv}</td><td>${r.date}</td><td>${r.amount}</td><td>${r.method}</td><td>${r.received}</td><td><span class="prod-pill ${r.status==='Paid'?'high':'low'}">${r.status}</span></td><td><span class="ra-mini" style="display:inline-flex;">👁</span></td></tr>`
  ).join('');
}
function loadAccountBilling(){
  const account = document.getElementById('al-billing-account').value;
  const label = document.getElementById('ph-account-label');
  if(label) label.textContent = '— '+account;
  renderPaymentHistory(account);
}
function saveAccountBilling(){
  const note = document.getElementById('bl-saved-note');
  note.style.display = 'inline';
  setTimeout(()=> note.style.display='none', 2500);
}
function addManualPayment(){
  const account = document.getElementById('al-billing-account').value;
  if(!PAYMENT_HISTORY[account]) PAYMENT_HISTORY[account] = [];
  const history = PAYMENT_HISTORY[account];
  const lastAmount = history.length ? history[0].amount : '$0';
  const today = new Date().toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
  history.unshift({ inv:String(paymentInvoiceCounter++), date:today, amount:lastAmount, method:'Manual entry', received:today, status:'Paid' });
  renderPaymentHistory(account);
}
loadAccountBilling();

function addBrandBlock(list = document.getElementById('ca-brands-list')) {
  const block = document.createElement('div');
  block.className = 'ca-brand-block';
  block.innerHTML = `
    <div class="ca-brand-remove" onclick="this.closest('.ca-brand-block').remove(); updateCASummary();">✕ Remove brand</div>
    <div class="field-row">
      <div><span class="field-label">Brand name</span><input class="field-input" type="text" placeholder="e.g. Orange Café" oninput="updateCASummary()"></div>
      <div><span class="field-label">Custom App <span class="ca-price-tag">$59/mo</span></span>
        <div class="ca-bill-toggle ca-customapp-toggle">
          <div class="ca-bill-opt active" onclick="setCustomApp(this,false)">No</div>
          <div class="ca-bill-opt" onclick="setCustomApp(this,true)">Yes</div>
        </div>
      </div>
    </div>
    ${document.getElementById('ca-brand-fields-template').innerHTML}
    <div class="ca-countries-list">${countryBlockHTML()}</div>
    <div class="ca-add-country" onclick="addCountryBlock(this)">+ Add another country</div>`;
  list.appendChild(block);
  updateCASummary();
  return block;
}
function countryBlockHTML(){
  return `<div class="ca-country-block">
      <div class="ca-country-head">
        <span class="ca-country-flag">🌍</span>
        <input class="field-input ca-country-name" type="text" placeholder="Country name" style="margin-bottom:0;">
        <span class="ca-country-remove" onclick="removeCountryBlock(this)">✕ Remove country</span>
      </div>
      <div class="ca-locations-list">${locationItemHTML()}</div>
      <div class="ca-add-location" onclick="addLocationRow(this)">+ Add location in this country <span class="ca-price-tag">$39/mo each</span></div>
    </div>`;
}
function locationItemHTML(){
  return `<div class="ca-loc-item" data-status="active">
      <span class="ca-loc-type">Other <span class="ca-price-tag">$39/mo</span></span>
      <input class="field-input ca-loc-name" type="text" placeholder="Location name" oninput="updateCASummary()">
      <span class="loc-status-badge active">Active</span>
      <div class="loc-actions"><span class="loc-act deactivate" onclick="deactivateLocation(this)">Deactivate</span></div>
      ${document.getElementById('ca-location-fields-template').innerHTML}
    </div>`;
}
function addCountryBlock(el){
  const list = el.previousElementSibling; // .ca-countries-list
  const wrap = document.createElement('div');
  wrap.innerHTML = countryBlockHTML();
  list.appendChild(wrap.firstElementChild);
  updateCASummary();
}
function removeCountryBlock(el){
  el.closest('.ca-country-block').remove();
  updateCASummary();
}
function addLocationRow(el){
  const locList = el.previousElementSibling; // .ca-locations-list
  const wrap = document.createElement('div');
  wrap.innerHTML = locationItemHTML();
  locList.appendChild(wrap.firstElementChild);
  updateCASummary();
}
function deactivateLocation(el){
  const item = el.closest('.ca-loc-item');
  item.dataset.status = 'inactive';
  item.querySelector('.loc-status-badge').textContent = 'Inactive';
  item.querySelector('.loc-status-badge').className = 'loc-status-badge inactive';
  item.querySelector('.ca-loc-name').disabled = true;
  item.querySelector('.loc-actions').innerHTML = `<span class="loc-act reactivate" onclick="reactivateLocation(this)">Reactivate</span><span class="loc-act harddelete" onclick="hardDeleteLocation(this)">🗑 Delete permanently</span>`;
  updateCASummary();
}
function reactivateLocation(el){
  const item = el.closest('.ca-loc-item');
  item.dataset.status = 'active';
  item.querySelector('.loc-status-badge').textContent = 'Active';
  item.querySelector('.loc-status-badge').className = 'loc-status-badge active';
  item.querySelector('.ca-loc-name').disabled = false;
  item.querySelector('.loc-actions').innerHTML = `<span class="loc-act deactivate" onclick="deactivateLocation(this)">Deactivate</span>`;
  updateCASummary();
}
function hardDeleteLocation(el){
  if(!confirm('Permanently delete this location? This cannot be undone.')) return;
  el.closest('.ca-loc-item').remove();
  updateCASummary();
}
function setCustomApp(el, on){
  el.closest('.ca-customapp-toggle').querySelectorAll('.ca-bill-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  el.closest('.ca-brand-block').dataset.customapp = on ? '1' : '0';
  updateCASummary();
}
function setBillCycle(el, cycle){
  el.closest('.ca-bill-toggle').querySelectorAll('.ca-bill-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  caBillCycle = cycle;
  updateCASummary();
}
function selectOptional(group, el){
  el.classList.toggle('checked');
  recomputeOptionalGroup(group);
}
function recomputeOptionalGroup(group){
  let sum = 0;
  document.querySelectorAll(`.ca-radio-row[data-group="${group}"].checked`).forEach(row=>{
    const key = row.id.replace('ca-opt-','');
    const base = Number.parseFloat(row.dataset.value.replace(/[^0-9.-]/g, '')) || 0;
    sum += getEffectivePrice(key, base);
  });
  caOptionalSelections[group] = sum;
  const totalEl = document.getElementById('ca-total-'+group);
  if(totalEl) totalEl.textContent = '$'+sum.toLocaleString();
  updateCASummary();
}
function updateCASummary(){
  refreshAccountPriceLabels();
  const brands = document.querySelectorAll('#ca-brands-list .ca-brand-block');
  updateAccountDraftSummary();
  let totalActiveLocations = 0, totalInactiveLocations = 0, monthlyLicense = 0;
  brands.forEach(b=>{
    const activeItems = Array.from(b.querySelectorAll('.ca-loc-item[data-status="active"]'));
    const inactiveItems = b.querySelectorAll('.ca-loc-item[data-status="inactive"]').length;
    totalActiveLocations += activeItems.length;
    totalInactiveLocations += inactiveItems;
    activeItems.forEach((item, i)=>{
      const isPrimary = i === 0;
      const typeSpan = item.querySelector('.ca-loc-type');
      const rate = isPrimary ? getEffectivePrice('primary', CA_RATES.primary) : getEffectivePrice('other', CA_RATES.other);
      typeSpan.className = 'ca-loc-type' + (isPrimary ? ' primary' : '');
      typeSpan.innerHTML = (isPrimary ? 'Primary' : 'Other') + ` <span class="ca-price-tag">$${rate}/mo</span>`;
      monthlyLicense += rate;
    });
    if(b.dataset.customapp === '1') monthlyLicense += getEffectivePrice('customApp', CA_RATES.customApp);
  });
  const cycleMultiplier = caBillCycle === 'yearly' ? 12 * (1 - CA_RATES.annualDiscount / 100) : 1;
  const licenseRevenue = caBillCycle === 'free' ? 0 : Math.round(monthlyLicense * cycleMultiplier * 100) / 100;

  const integration = caOptionalSelections.integration || 0;
  const video = caOptionalSelections.video || 0;
  const live = caOptionalSelections.live || 0;
  const total = Math.round((licenseRevenue + integration + video + live) * 100) / 100;

  const locLabel = totalInactiveLocations ? `${totalActiveLocations} active / ${totalInactiveLocations} inactive` : `${totalActiveLocations}`;
  document.getElementById('ca-sum-brand-count').textContent = brands.length + ' / ' + locLabel;
  document.getElementById('ca-sum-license').textContent = caBillCycle === 'free' ? 'Ad-Supported' : '$'+licenseRevenue.toLocaleString();
  document.getElementById('ca-sum-integration').textContent = '$'+integration.toLocaleString();
  document.getElementById('ca-sum-video').textContent = '$'+video.toLocaleString();
  document.getElementById('ca-sum-live').textContent = '$'+live.toLocaleString();
  document.getElementById('ca-sum-total').textContent = '$'+total.toLocaleString();
  const cycleLabel = caBillCycle === 'yearly' ? 'Annual' : (caBillCycle === 'monthly' ? 'Monthly' : 'Free — Ads');
  document.getElementById('ca-sum-cycle').textContent = cycleLabel;
  document.getElementById('ca-sum-cycle2').textContent = caBillCycle === 'free' ? 'ad-supported, no license fee' : caBillCycle;
}
updateCASummary();
initOverrideGate();

// ===== Online Now map modal =====
function openOnlineNow(){ document.getElementById('modal-online').classList.add('open'); }
function closeOnlineNow(){ document.getElementById('modal-online').classList.remove('open'); }
document.getElementById('modal-online').addEventListener('click', e=>{ if(e.target.id==='modal-online') closeOnlineNow(); });
function highlightDot(n, on){
  const g = document.getElementById('onlinedot-'+n);
  if(!g) return;
  g.querySelectorAll('.map-dot, .map-dot-ring').forEach(el=>el.classList.toggle('highlighted', on));
}

// ===== Countries modal =====
function openCountries(){ document.getElementById('modal-countries').classList.add('open'); }
function closeCountries(){ document.getElementById('modal-countries').classList.remove('open'); }
document.getElementById('modal-countries').addEventListener('click', e=>{ if(e.target.id==='modal-countries') closeCountries(); });
function highlightCountry(code, on){
  const g = document.getElementById('countrydot-'+code);
  if(!g) return;
  g.querySelectorAll('.country-dot').forEach(el=>el.classList.toggle('highlighted', on));
}

// ======================================
// ASSIGNED USER SEARCH
// ======================================

let assignedSearchTimer = null;

function filterAssignedUsers() {

    clearTimeout(assignedSearchTimer);

    const input = document.getElementById('ts-assignto-input');
    const dropdown = document.getElementById('ts-assignto-dropdown');

    const query = input.value.trim();

    if (query.length < 2) {
        dropdown.innerHTML = '';
        dropdown.classList.remove('open');
        return;
    }

    assignedSearchTimer = setTimeout(async () => {

        try {

            dropdown.innerHTML = '<div class="ts-empty-note">Searching...</div>';
            dropdown.classList.add('open');

            const response = await fetch(
                `/taskmanager/api/team-members/?q=${encodeURIComponent(query)}`
            );

            const data = await response.json();

            console.log(data);

            if (!response.status || !data.results) {
                throw new Error(data.message || 'Unable to search users.');
            }

            if (!data.results.length) {
                dropdown.innerHTML =
                    '<div class="ts-empty-note">No matching team members</div>';
                return;
            }

            dropdown.innerHTML = '';

            data.results.forEach(user => {

                const option = document.createElement('div');
                option.className = 'ts-option';

                const avatar = document.createElement('div');
                avatar.className = 'a';

                const name = user.name || 'User';
                avatar.textContent = name
                    .split(' ')
                    .filter(Boolean)
                    .slice(0, 2)
                    .map(part => part.charAt(0))
                    .join('')
                    .toUpperCase();

                const main = document.createElement('div');
                main.className = 'ts-option-main';

                const bold = document.createElement('b');
                bold.textContent = name;

                const email = document.createElement('span');
                email.textContent = user.email || '';

                main.appendChild(bold);
                main.appendChild(email);

                option.appendChild(avatar);
                option.appendChild(main);

                option.addEventListener('mousedown', function(e) {
                    e.preventDefault();
                    selectAssignedUser(user);
                });

                dropdown.appendChild(option);
            });

        } catch (error) {

            dropdown.innerHTML =
                '<div class="ts-empty-note">Unable to load team members</div>';

            console.error(error);
        }

    }, 300);
}

function selectAssignedUser(user) {

    selectedAssignedUser = user;

    const chips = document.getElementById('ts-assignto-chips');

    chips.innerHTML = '';

    const chip = document.createElement('div');
    chip.className = 'ts-chip';

    const avatar = document.createElement('div');
    avatar.className = 'a';
    avatar.textContent = user.name
        .split(' ')
        .filter(Boolean)
        .slice(0, 2)
        .map(part => part.charAt(0))
        .join('')
        .toUpperCase();

    const name = document.createTextNode(user.name + ' ');

    const remove = document.createElement('span');
    remove.className = 'rm';
    remove.textContent = '✕';

    remove.addEventListener('click', removeAssignedUser);

    chip.appendChild(avatar);
    chip.appendChild(name);
    chip.appendChild(remove);

    chips.appendChild(chip);

    document.getElementById('ts-assignto-input').value = '';

    closeAssignedDropdown();
}

function removeAssignedUser() {

    selectedAssignedUser = null;

    document.getElementById('ts-assignto-chips').innerHTML = '';
}

function closeAssignedDropdown() {

    const dropdown = document.getElementById('ts-assignto-dropdown');

    dropdown.classList.remove('open');
}

// ======================================
// CREATE ITEM
// ======================================

let selectedAssignedUser = null;
let selectedImageFiles = [];
let selectedVideoFile = null;

function openCreateItem(cat) {

    document.getElementById('modal-createitem').classList.add('open');

    const target = document.querySelector(
        `.citem-cat[data-cat="${cat}"]`
    ) || document.querySelector('.citem-cat');

    setItemCategory(target, cat);

    resetCreateItemForm();
    selectedAssigneeId = null;
    initTeamSearch('assignto', 'single', []);
    resetUploads();
}

function closeCreateItem() {
    document.getElementById('modal-createitem').classList.remove('open');
}

function setItemCategory(el, cat) {

    if (!el) return;

    document.querySelectorAll('.citem-cat').forEach(o => {
        o.classList.remove('active');
    });

    el.classList.add('active');
}

function getSelectedCategory() {

    const active = document.querySelector('.citem-cat.active');

    return active ? active.dataset.cat : '';
}

function resetCreateItemForm() {

    selectedAssignedUser = null;
    selectedImageFiles = [];
    selectedVideoFile = null;

    document.getElementById('citem-title').value = '';
    document.getElementById('citem-description').value = '';

    document.getElementById('ts-assignto-chips').innerHTML = '';
    document.getElementById('ts-assignto-input').value = '';
    document.getElementById('ts-assignto-dropdown').innerHTML = '';

    document.getElementById('citem-img-input').value = '';
    document.getElementById('citem-video-input').value = '';

    resetUploads();
}




// ===== Dashboard: live clock =====

function tickLiveClock() {

    const now = new Date();

    const dateElement = document.getElementById('live-date');
    const timeElement = document.getElementById('live-time');

    if (dateElement) {
        dateElement.textContent = now.toLocaleDateString('en-IN', {
            weekday: 'long',
            day: 'numeric',
            month: 'long',
            year: 'numeric'
        });
    }

    if (timeElement) {
        timeElement.textContent = now.toLocaleTimeString('en-GB', {
            hour: '2-digit',
            minute: '2-digit',
            second: '2-digit',
            hour12: false
        });
    }

    // Update today's working time only when clocked in
    if (clockedIn) {
        todayTotalSeconds++;
        updateTodayTotal(todayTotalSeconds);
    }
}

function tmDescriptionText(value) {
    const element = document.createElement('div');
    element.innerHTML = value || '';

    return element.textContent || element.innerText || '';
}


// ===== Dashboard: clock in/out =====
let clockedIn = false, sessionSeconds = 0, sessionInterval = null;

function getCookie(name) {
    let cookieValue = null;

    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');

        for (let cookie of cookies) {
            cookie = cookie.trim();

            if (cookie.startsWith(name + '=')) {
                cookieValue = decodeURIComponent(
                    cookie.substring(name.length + 1)
                );
                break;
            }
        }
    }

    return cookieValue;
}




async function toggleClock() {

    const btn = document.getElementById('clock-btn');
    const dot = document.getElementById('clock-dot');
    const label = document.getElementById('clock-label');
    const overlay = document.getElementById('lock-overlay');

    if (btn.disabled) return;

    btn.disabled = true;

    try {

        const isClockingOut = clockedIn;

        const url = isClockingOut
            ? '/accounts/attendance/clock-out/'
            : '/accounts/attendance/clock-in/';

        const response = await fetch(url, {
            method: 'POST',
            headers: {
                'X-CSRFToken': getCookie('csrftoken'),
                'Content-Type': 'application/json'
            },
            credentials: 'same-origin'
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            alert(data.message || 'Attendance operation failed.');
            return;
        }

        if (isClockingOut) {

            // CLOCK OUT
            clockedIn = false;

            if (sessionInterval) {
                clearInterval(sessionInterval);
                sessionInterval = null;
            }

            sessionSeconds = data.total_seconds || 0;

            document.getElementById('session-timer').textContent =
                formatTime(sessionSeconds);

            btn.textContent = 'Clock In';
            btn.classList.remove('out');
            btn.classList.add('in');

            dot.classList.remove('on');
            label.textContent = 'Clocked Out';

            overlay?.classList.remove('unlocked');

        } else {

            // CLOCK IN
            clockedIn = true;

            btn.textContent = 'Clock Out';
            btn.classList.remove('in');
            btn.classList.add('out');

            dot.classList.add('on');
            label.textContent = 'Clocked In';

            overlay?.classList.add('unlocked');

            switchViewByName('dashboard');

            document.querySelectorAll('.rnav-item')
                .forEach(i => i.classList.remove('active'));

            document.querySelectorAll('.rnav-sub-item')
                .forEach(i => i.classList.remove('active'));

            document.querySelector('.rnav-item[onclick*="dashboard"]')
                ?.classList.add('active');

            // Start new session timer
            sessionSeconds = 0;

            if (sessionInterval) {
                clearInterval(sessionInterval);
            }

            sessionInterval = setInterval(() => {

                sessionSeconds++;

                const timer = document.getElementById('session-timer');

                if (timer) {
                    timer.textContent = formatTime(sessionSeconds);
                }

            }, 1000);

        }

        showSuccess(data.message);

    } catch (error) {

        console.error('Attendance Error:', error);
        showError('Something went wrong. Please try again.');

    } finally {

        btn.disabled = false;

    }
}

tickLiveClock();

setInterval(tickLiveClock, 1000);



function formatTime(s){
  const h = Math.floor(s/3600).toString().padStart(2,'0');
  const m = Math.floor((s%3600)/60).toString().padStart(2,'0');
  const sec = (s%60).toString().padStart(2,'0');
  return `${h}:${m}:${sec}`;
}

// ===== Dashboard: task tracking =====
let activeTaskBtn = null;
function trackTask(btn, name){
  if(activeTaskBtn) activeTaskBtn.classList.remove('active');
  if(activeTaskBtn === btn){ activeTaskBtn = null; document.getElementById('active-task-name').textContent = 'No task selected'; return; }
  btn.classList.add('active'); activeTaskBtn = btn;
  document.getElementById('active-task-name').textContent = name;
}

// ===== Weekly Meeting =====
function showQTab(el, name){
  document.querySelectorAll('.stab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  document.querySelectorAll('.qtab').forEach(t=>t.classList.remove('active'));
  document.getElementById('qtab-'+name).classList.add('active');
}
function selectMeeting(el, id){
  document.querySelectorAll('.meeting-row').forEach(r=>r.classList.remove('selected'));
  el.classList.add('selected');
  document.querySelectorAll('.meeting-detail').forEach(d=>d.style.display='none');
  document.getElementById('detail-'+id).style.display='block';
}
function toggleTopic(el){
  el.classList.toggle('checked');
  el.textContent = el.classList.contains('checked') ? '✓' : '';
  el.closest('.topic-card').classList.toggle('done', el.classList.contains('checked'));
}
let meetingRosterLoading = false;

async function openSchedule() {
    const modal = document.getElementById('modal-schedule');
    modal.classList.add('open');

    if (meetingRosterLoading || teamSearchState.meetinginvite) return;

    const inviteInput = document.getElementById('ts-meetinginvite-input');
    const messageEl = document.getElementById('meeting-create-message');
    meetingRosterLoading = true;
    inviteInput.disabled = true;
    messageEl.textContent = 'Loading team members...';

    try {
        const response = await fetch('/taskmanager/api/weekly-meeting-users/', {
            credentials: 'same-origin',
            headers: { 'Accept': 'application/json' }
        });
        const data = await response.json();

        if (!response.ok || !data.status || !Array.isArray(data.users)) {
            throw new Error(data.message || 'Unable to load team members.');
        }

        initTeamSearch('meetinginvite', 'multi', data.users, true);
        messageEl.textContent = '';
        inviteInput.disabled = false;
    } catch (error) {
        console.error('Meeting users error:', error);
        messageEl.textContent = 'Unable to load team members. Reopen the form to retry.';
    } finally {
        meetingRosterLoading = false;
    }
}
function closeSchedule(){ document.getElementById('modal-schedule').classList.remove('open'); }
document.getElementById('modal-schedule').addEventListener('click', e=>{ if(e.target.id==='modal-schedule') closeSchedule(); });

// ===== Time Off =====
function showMonth(el, name){
  document.querySelectorAll('.mtab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  document.querySelectorAll('.cal-month').forEach(m=>m.classList.remove('active'));
  document.getElementById('cal-'+name).classList.add('active');
}
function resolveApproval(btn){
  const row = btn.closest('.approval-row');
  row.style.opacity = '0.3'; row.style.pointerEvents = 'none';
  setTimeout(()=>{
    row.remove();
    if(document.querySelectorAll('.approval-row').length === 0){
      document.getElementById('empty-approvals').style.display = 'block';
    }
  }, 300);
}

function openRequest() {
    const modal = document.getElementById('modal-request');
    const form = document.getElementById('leave-request-form');

    document.getElementById('leave-session').value = '';
    document.getElementById('leave-session-wrapper').style.display = 'none';
    document.getElementById('leave-session').required = false;
    document.getElementById('leave-end-date').disabled = false;

    if (!modal || !form) return;

    form.reset();

    document.getElementById('leave-duration').value = 'full';

    document.querySelectorAll(
        '#leave-duration-options .halfday-opt'
    ).forEach(option => {
        option.classList.toggle(
            'active',
            option.dataset.duration === 'full'
        );
    });

    const message = document.getElementById(
        'leave-request-message'
    );

    message.style.display = 'none';
    message.textContent = '';

    const today = new Date();
    const localDate = [
        today.getFullYear(),
        String(today.getMonth() + 1).padStart(2, '0'),
        String(today.getDate()).padStart(2, '0')
    ].join('-');

    document.getElementById('leave-start-date').min = localDate;
    document.getElementById('leave-end-date').min = localDate;

    modal.classList.add('open');
}

function closeRequest() {
    document.getElementById('modal-request')
        ?.classList.remove('open');
}

// =====================================
// FULL / HALF DAY SELECTION
// =====================================


function selectLeaveDuration(option) {
    const container = document.getElementById(
        'leave-duration-options'
    );

    if (!container || !container.contains(option)) return;

    const duration = option.dataset.duration;

    container.querySelectorAll('.halfday-opt')
        .forEach(item => {
            item.classList.toggle('active', item === option);
        });

    document.getElementById('leave-duration').value = duration;

    const sessionWrapper = document.getElementById(
        'leave-session-wrapper'
    );

    const session = document.getElementById('leave-session');
    const startDate = document.getElementById('leave-start-date');
    const endDate = document.getElementById('leave-end-date');

    if (duration === 'half') {
        sessionWrapper.style.display = 'block';
        session.required = true;

        // Half day must be a single date
        if (startDate.value) {
            endDate.value = startDate.value;
        }

        endDate.disabled = true;
    } else {
        sessionWrapper.style.display = 'none';
        session.required = false;
        session.value = '';
        endDate.disabled = false;
    }
}


document.getElementById('leave-duration-options')
    ?.addEventListener('click', function(event) {
        const option = event.target.closest(
            '.halfday-opt[data-duration]'
        );

        if (option) selectLeaveDuration(option);
    });

document.getElementById('leave-duration-options')
    ?.addEventListener('keydown', function(event) {
        if (event.key !== 'Enter' && event.key !== ' ') return;

        const option = event.target.closest(
            '.halfday-opt[data-duration]'
        );

        if (option) {
            event.preventDefault();
            selectLeaveDuration(option);
        }
    });

// =====================================
// KEEP END DATE VALID
// =====================================


document.getElementById('leave-start-date')
    ?.addEventListener('change', function () {

        const endDate = document.getElementById('leave-end-date');

        const duration = document.getElementById(
            'leave-duration'
        ).value;

        endDate.min = this.value;

        if (duration === 'half') {
            endDate.value = this.value;
        } else if (endDate.value && endDate.value < this.value) {
            endDate.value = this.value;
        }
    });


// =====================================
// SUBMIT LEAVE REQUEST
// =====================================

document.getElementById('leave-request-form')
    ?.addEventListener('submit', async function(event) {
        event.preventDefault();

        const startDate = document.getElementById(
            'leave-start-date'
        ).value;

        const endDate = document.getElementById(
            'leave-end-date'
        ).value;

        const category = document.getElementById(
            'leave-category'
        ).value;

        const duration = document.getElementById(
            'leave-duration'
        ).value;

        const reason = document.getElementById(
            'leave-reason'
        ).value.trim();

        const message = document.getElementById(
            'leave-request-message'
        );

        const session = document.getElementById('leave-session').value;


        if (duration === 'half') {

            if (startDate !== endDate) {
                message.textContent =
                    'Half-day leave is allowed for a single date only.';
                return;
            }

            if (!['morning', 'afternoon'].includes(session)) {
                message.textContent =
                    'Please select Morning or Afternoon session.';
                return;
            }
        }


        const button = document.getElementById(
            'leave-submit-btn'
        );

        message.style.display = 'block';
        message.style.color = '#b91c1c';

        if (!startDate || !endDate || endDate < startDate) {
            message.textContent = 'Please select valid leave dates.';
            return;
        }

        if (duration === 'half' && startDate !== endDate) {
            message.textContent =
                'Half-day leave must have the same start and end date.';
            return;
        }

        button.disabled = true;
        button.textContent = 'Submitting...';

        try {
            const response = await fetch(
                '/timeoff/api/leave/request/',
                {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'Accept': 'application/json',
                        'Content-Type':
                            'application/x-www-form-urlencoded;charset=UTF-8',
                        'X-CSRFToken': getTimeOffCSRFToken()
                    },
                    body: new URLSearchParams({
                        category,
                        start_date: startDate,
                        end_date: endDate,
                        duration,
                        reason,
                        session: duration === 'half' ? session : '',
                    })
                }
            );

            const result = await response.json();

            if (!response.ok || !result.status) {
                throw new Error(
                    result.message || 'Unable to submit leave request.'
                );
            }

            message.style.color = '#15803d';
            message.textContent =
                'Leave request submitted successfully. Awaiting approval.';

            await loadTimeOffDashboard();

            closeRequest();

        } catch (error) {
            message.style.color = '#b91c1c';
            message.textContent = error.message;
        } finally {
            button.disabled = false;
            button.textContent = 'Submit Request';
        }
    });


document.getElementById('modal-request').addEventListener('click', e=>{ if(e.target.id==='modal-request') closeRequest(); });
document.querySelectorAll('.halfday-opt').forEach(opt=>{
  opt.addEventListener('click', ()=>{
    document.querySelectorAll('.halfday-opt').forEach(o=>o.classList.remove('active'));
    opt.classList.add('active');
  });
});

// ===== Summary period switching =====
const PERIOD_DATA = {
  daily: { hours:'6.1h', tasks:'8', prod:'91%', fixes:'2', chartTitle:'Tasks completed — today by hour', bars:[20,45,70,30,60,85,55] },
  weekly: { hours:'31.4h', tasks:'42', prod:'88%', fixes:'9', chartTitle:'Tasks completed — last 7 days', bars:[55,80,64,95,40,20,15] },
  monthly: { hours:'128h', tasks:'176', prod:'86%', fixes:'34', chartTitle:'Tasks completed — last 4 weeks', bars:[65,72,58,90] }
};
function showPeriod(el, name){
  document.querySelectorAll('.ptab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  const d = PERIOD_DATA[name];
  document.getElementById('sstat-hours').textContent = d.hours;
  document.getElementById('sstat-tasks').textContent = d.tasks;
  document.getElementById('sstat-prod').textContent = d.prod;
  document.getElementById('sstat-fixes').textContent = d.fixes;
  document.getElementById('chart-title').textContent = d.chartTitle;
  const chart = document.getElementById('summary-chart');
  const labels = name==='monthly' ? ['Wk 1','Wk 2','Wk 3','Wk 4'] : ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
  chart.innerHTML = d.bars.map((h,i)=>`<div class="sc-col"><div class="sc-bar" style="height:${h}px;"></div><span class="sc-lbl">${labels[i]}</span></div>`).join('');
}

// ===== Team Accounts: Add Member modal =====
// ===== Video Library =====
function openCreateVideo(){ document.getElementById('modal-createvideo').classList.add('open'); }
function closeCreateVideo(){ document.getElementById('modal-createvideo').classList.remove('open'); }
document.getElementById('modal-createvideo')?.addEventListener('click', e=>{ if(e.target.id==='modal-createvideo') closeCreateVideo(); });
function generateVideo(){
  const title = document.getElementById('cv-title').value.trim() || 'Untitled Video';
  const prompt = document.getElementById('cv-prompt').value.trim();
  if(!prompt){ alert('Describe what the video should cover.'); return; }
  closeCreateVideo();
  document.getElementById('cv-title').value = ''; document.getElementById('cv-prompt').value = '';
  const grid = document.getElementById('video-grid');
  const card = document.createElement('div');
  card.className = 'video-card generating';
  card.innerHTML = `<div class="video-thumb generating"><div class="video-spinner"></div></div><div class="video-card-body"><b>${title}</b><span class="video-meta">🤖 AI is generating this now…</span></div>`;
  grid.prepend(card);
  const countEl = document.getElementById('vl-generating-count');
  if(countEl) countEl.textContent = (parseInt(countEl.textContent)||0) + 1;
  setTimeout(()=>{
    card.className = 'video-card';
    card.innerHTML = `<div class="video-thumb"><div class="video-play-ic">▶</div><span class="video-duration">2:14</span></div><div class="video-card-body"><b>${title}</b><span class="video-meta">Created just now · Not yet used</span><div class="video-card-actions"><button class="ai-suggest-btn regen">Preview</button><button class="ai-suggest-btn use" onclick="sendVideoToFeed('${title.replace(/'/g,"\\'")}')">Send to Feed</button></div></div>`;
    if(countEl) countEl.textContent = Math.max(0, (parseInt(countEl.textContent)||1) - 1);
  }, 3500);
}
function sendVideoToFeed(title){
  switchViewByName('feedcomposer');
  const typeVideoBtn = document.getElementById('fc-type-video');
  if(typeVideoBtn) typeVideoBtn.click();
  const videoSelect = document.getElementById('fc-video-select');
  if(videoSelect){
    const opt = Array.from(videoSelect.options).find(o=>o.textContent === title);
    if(opt) videoSelect.value = opt.value; else { videoSelect.insertAdjacentHTML('afterbegin', `<option value="custom">${title}</option>`); videoSelect.value = 'custom'; }
  }
  updateFeedPreview();
}

// ===== Feed Composer =====
function setFeedType(el, type){
  el.closest('.ca-bill-toggle').querySelectorAll('.ca-bill-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  const videoField = document.getElementById('fc-video-field');
  if(videoField) videoField.style.display = type==='video' ? 'block' : 'none';
  updateFeedPreview();
}
function setFeedAudience(el, type){
  document.querySelectorAll('#fc-audience-row .role-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  document.querySelectorAll('.fc-audience-sub').forEach(s=>s.style.display='none');
  const sub = document.getElementById('fc-audience-'+type);
  if(sub) sub.style.display = 'block';
  updateFeedPreview();
}
function setFeedSchedule(el, isScheduled){
  el.closest('.ca-bill-toggle').querySelectorAll('.ca-bill-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  const field = document.getElementById('fc-schedule-field');
  if(field) field.style.display = isScheduled ? 'block' : 'none';
}
function updateFeedPreview(){
  const titleInput = document.getElementById('fc-title');
  const bodyInput = document.getElementById('fc-body');
  const previewTitle = document.getElementById('fc-preview-title');
  const previewBody = document.getElementById('fc-preview-body');
  if(previewTitle) previewTitle.textContent = (titleInput?.value.trim()) || 'Untitled message';
  if(previewBody) previewBody.textContent = (bodyInput?.value.trim()) || 'Your message will appear here as you type it.';
  const isVideo = document.getElementById('fc-type-video')?.classList.contains('active');
  const previewVideo = document.getElementById('fc-preview-video');
  if(previewVideo) previewVideo.style.display = isVideo ? 'flex' : 'none';
  if(isVideo){
    const select = document.getElementById('fc-video-select');
    const previewVideoTitle = document.getElementById('fc-preview-video-title');
    if(select && previewVideoTitle) previewVideoTitle.textContent = select.options[select.selectedIndex]?.textContent || '';
  }
}
function sendFeedMessage(){
  const title = document.getElementById('fc-title').value.trim();
  if(!title){ alert('Give the message a title before sending.'); return; }
  const isVideo = document.getElementById('fc-type-video')?.classList.contains('active');
  const audienceOpt = document.querySelector('#fc-audience-row .role-opt.active b');
  const audienceLabel = audienceOpt ? audienceOpt.textContent : 'All Users';
  const tbody = document.getElementById('campaign-history-body');
  if(tbody){
    const today = new Date().toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
    const row = document.createElement('tr');
    row.innerHTML = `<td><b>${title}</b></td><td>${today}</td><td>${isVideo?'🎥 Video':'📝 Text'}</td><td>${audienceLabel}</td><td>—</td><td><span class="prod-pill high">Sent</span></td>`;
    tbody.prepend(row);
  }
  alert('Sent — this now appears in the target audience\'s DONE feed.');
  document.getElementById('fc-title').value = ''; document.getElementById('fc-body').value = '';
  updateFeedPreview();
}

// ===== Customer Journey =====
function addTouchpointForm(col){
  const existing = document.querySelector(`#jt-list-${col} .jt-add-form`);
  if(existing) return;
  const container = document.getElementById('jt-list-'+col);
  const form = document.createElement('div');
  form.className = 'jt-add-form';
  form.innerHTML = `
    <input class="field-input" type="text" placeholder="Touchpoint title" id="jt-new-title-${col}" style="margin-bottom:8px;">
    <input class="field-input" type="text" placeholder="Trigger — e.g. Day 5, or a page/event" id="jt-new-trigger-${col}" style="margin-bottom:8px;">
    <select class="field-select" id="jt-new-channel-${col}" style="margin-bottom:8px;"><option>📣 Feed</option><option>✉️ Email</option><option>🌐 Website Chat</option><option>📣 Feed + ✉️ Email</option></select>
    <div style="display:flex; gap:8px;"><button class="ai-suggest-btn use" style="flex:1;" onclick="saveTouchpoint('${col}')">Add</button><button class="ai-suggest-btn regen" style="flex:1;" onclick="this.closest('.jt-add-form').remove()">Cancel</button></div>`;
  container.appendChild(form);
}
function saveTouchpoint(col){
  const title = document.getElementById('jt-new-title-'+col).value.trim();
  const trigger = document.getElementById('jt-new-trigger-'+col).value.trim();
  const channel = document.getElementById('jt-new-channel-'+col).value;
  if(!title){ alert('Give the touchpoint a title.'); return; }
  const container = document.getElementById('jt-list-'+col);
  const form = container.querySelector('.jt-add-form');
  const card = document.createElement('div');
  card.className = 'jt-card';
  card.innerHTML = `<div class="jt-card-top"><b>${title}</b><span class="jt-status active">Active</span></div><div class="jt-meta-row"><span class="jt-trigger">${trigger||'—'}</span></div><div class="jt-channel-row"><span class="jt-channel">${channel}</span></div>`;
  container.insertBefore(card, form);
  form.remove();
}

// ===== Prospects & Funnel =====
const FUNNEL_STAGE_LABELS = { newlead:'New Lead', contacted:'Contacted', demo:'Demo Booked', trial:'Trial Started', converted:'Converted' };
const FUNNEL_STAGE_ACTIONS = { newlead:"Move → Contacted", contacted:"Move → Demo", demo:"Move → Trial", trial:"Mark Converted", converted:null };
const FUNNEL_STAGE_NEXT = { newlead:'contacted', contacted:'demo', demo:'trial', trial:'converted' };
function openAddProspect(){ document.getElementById('modal-addprospect').classList.add('open'); }
function closeAddProspect(){ document.getElementById('modal-addprospect').classList.remove('open'); }
document.getElementById('modal-addprospect')?.addEventListener('click', e=>{ if(e.target.id==='modal-addprospect') closeAddProspect(); });
let newProspectCounter = 9;
function nowStamp(){
  return new Date().toLocaleString('en-GB', {day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit'});
}
function addProspect(){
  const name = document.getElementById('ap-name').value.trim();
  const company = document.getElementById('ap-company').value.trim();
  const owner = document.getElementById('ap-owner').value;
  const source = document.getElementById('ap-source').value;
  const code = document.getElementById('ap-code').value.trim();
  if(!name){ alert('Give the prospect a name.'); return; }
  closeAddProspect();
  let sourceTag = '<span class="pc-source website">🌐 Website</span>';
  if(source==='cold') sourceTag = '<span class="pc-source cold">📞 Cold Outreach</span>';
  if(source==='partner') sourceTag = '<span class="pc-source partner">🤝 Partner</span>';
  if(source==='referral') sourceTag = `<span class="pc-source referral">🎁 Referral · ${code||'—'}</span>`;
  newProspectCounter++;
  const id = 'p'+newProspectCounter;
  const stamp = nowStamp();
  PROSPECTS_STATE[id] = { name, company, temp:'average', contacts:1, activity:[{ts:stamp, by:CURRENT_USER.name, text:`Lead created — source: ${source}.`}] };
  const card = document.createElement('div');
  card.className = 'prospect-card';
  card.dataset.id = id;
  card.setAttribute('onclick', `openProspectDetail('${id}')`);
  card.innerHTML = `<div class="pc-temp-badge average" id="pc-temp-${id}">🕐 Average</div><b>${name}</b><span class="pc-company">${company||'—'}</span><div class="pc-tags">${sourceTag}</div><span class="pc-owner">${owner}</span><span class="pc-timestamp" id="pc-ts-${id}">Entered ${stamp}</span><div class="pc-actions"><span class="pc-act" onclick="event.stopPropagation(); moveProspect(this,'contacted')">Move → Contacted</span></div>`;
  document.getElementById('funnel-newlead').appendChild(card);
  updateFunnelCounts();
  ['ap-name','ap-company','ap-email','ap-code'].forEach(idf=>document.getElementById(idf).value='');
}
function moveProspect(actEl, toStage){
  const card = actEl.closest('.prospect-card');
  const id = card.dataset.id;
  document.getElementById('funnel-'+toStage).appendChild(card);
  const nextStage = FUNNEL_STAGE_NEXT[toStage];
  const actionsDiv = card.querySelector('.pc-actions');
  const stamp = nowStamp();
  const tsLabel = toStage === 'converted' ? 'Converted' : 'Moved';
  const tsEl = card.querySelector('.pc-timestamp');
  if(tsEl) tsEl.textContent = `${tsLabel} ${stamp}`;
  if(id && PROSPECTS_STATE[id]){
    PROSPECTS_STATE[id].activity.unshift({ ts: stamp, by: CURRENT_USER.name, text: `Moved to ${FUNNEL_STAGE_LABELS[toStage]}.` });
  }
  if(toStage === 'converted'){
    card.classList.add('converted');
    actionsDiv.innerHTML = `<span class="pc-act done">✓ Now an Account</span>`;
  } else {
    actionsDiv.innerHTML = `<span class="pc-act" onclick="event.stopPropagation(); moveProspect(this,'${nextStage}')">${FUNNEL_STAGE_ACTIONS[toStage]}</span>`;
  }
  updateFunnelCounts();
}
function updateFunnelCounts(){
  ['newlead','contacted','demo','trial','converted'].forEach(stage=>{
    const col = document.getElementById('funnel-'+stage);
    const countEl = col?.closest('.funnel-col')?.querySelector('.funnel-count');
    if(col && countEl) countEl.textContent = col.querySelectorAll('.prospect-card').length;
  });
  const total = document.querySelectorAll('#view-prospects .prospect-card').length;
  const totalEl = document.getElementById('pf-total-count');
  if(totalEl) totalEl.textContent = total;
}

// ===== Prospect Detail Modal =====
let pdCurrentId = null;
function openProspectDetail(id){
  const p = PROSPECTS_STATE[id];
  if(!p) return;
  pdCurrentId = id;
  document.getElementById('pd-name').textContent = p.name;
  document.getElementById('pd-company').textContent = p.company;
  document.getElementById('pd-email').textContent = p.email || '—';
  document.querySelectorAll('#pd-temp-row .role-opt').forEach(o=>o.classList.toggle('active', o.dataset.temp === p.temp));
  document.getElementById('pd-temp-explainer').textContent = TEMP_CADENCE[p.temp];
  document.getElementById('pd-contact-count').textContent = `${p.contacts} of 7`;
  document.getElementById('pd-contact-fill').style.width = Math.min(100, (p.contacts/7)*100) + '%';
  renderProspectActivity(p);
  setProspectActionTab(document.querySelector('.pd-action-tab'), 'email');
  document.getElementById('modal-prospectdetail').classList.add('open');
}
function closeProspectDetail(){ document.getElementById('modal-prospectdetail').classList.remove('open'); }
document.getElementById('modal-prospectdetail')?.addEventListener('click', e=>{ if(e.target.id==='modal-prospectdetail') closeProspectDetail(); });
function renderProspectActivity(p){
  const log = document.getElementById('pd-activity-log');
  log.innerHTML = p.activity.map(a=>{
    const type = a.type || 'system';
    if(type === 'email'){
      return `<div class="pd-activity-item type-email"><div class="pd-meta"><span class="pd-type-tag">EMAIL</span><b>${a.by}</b> · ${a.ts}</div><span class="pd-subject">${a.subject||''}</span><p>${a.text}</p></div>`;
    }
    if(type === 'call'){
      return `<div class="pd-activity-item type-call"><div class="pd-meta"><span class="pd-type-tag">CALL</span><b>${a.by}</b> · ${a.ts}</div><p>${a.text}</p></div>`;
    }
    return `<div class="pd-activity-item"><div class="pd-meta"><b>${a.by}</b> · ${a.ts}</div><p>${a.text}</p></div>`;
  }).join('');
}
function setProspectTemp(el, temp){
  if(!pdCurrentId) return;
  document.querySelectorAll('#pd-temp-row .role-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('pd-temp-explainer').textContent = TEMP_CADENCE[temp];
  PROSPECTS_STATE[pdCurrentId].temp = temp;
  const badge = document.getElementById('pc-temp-'+pdCurrentId);
  if(badge){
    badge.className = 'pc-temp-badge '+temp;
    badge.textContent = temp==='hot' ? '🔥 Hot' : (temp==='solid' ? '✅ Solid' : '🕐 Average');
  }
}
function setProspectActionTab(el, tab){
  document.querySelectorAll('.pd-action-tab').forEach(t=>t.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('pd-email-form').style.display = tab==='email' ? 'block' : 'none';
  document.getElementById('pd-call-form').style.display = tab==='call' ? 'block' : 'none';
}
function bumpProspectContact(p, id){
  p.contacts++;
  document.getElementById('pd-contact-count').textContent = `${p.contacts} of 7`;
  document.getElementById('pd-contact-fill').style.width = Math.min(100, (p.contacts/7)*100) + '%';
  renderProspectActivity(p);
  if(p.contacts >= 7){ archiveProspect(id, p); }
}
function sendProspectEmail(){
  if(!pdCurrentId) return;
  const p = PROSPECTS_STATE[pdCurrentId];
  const subject = document.getElementById('pd-email-subject').value.trim();
  const body = document.getElementById('pd-email-body').value.trim();
  if(!subject || !body){ alert('Write a subject and a message before sending.'); return; }
  const stamp = nowStamp();
  p.activity.unshift({ ts: stamp, by: CURRENT_USER.name, type:'email', subject, text: body });
  EMAILS_SENT.unshift({ from: CURRENT_USER.name, fromEmail: (CURRENT_USER.name.split(' ')[0]||'').toLowerCase()+'@done.fyi', to: p.name, toEmail: p.email, subject, body, date: stamp, prospectId: pdCurrentId });
  document.getElementById('pd-email-subject').value = ''; document.getElementById('pd-email-body').value = '';
  bumpProspectContact(p, pdCurrentId);
  renderSentEmailsFolder();
  const activeFolderTitle = document.getElementById('inbox-folder-title');
  if(activeFolderTitle){
    renderInboxFolder(activeFolderTitle.textContent === 'Sent' ? 'sent' : 'inbox');
  }
}
function logProspectCall(){
  if(!pdCurrentId) return;
  const p = PROSPECTS_STATE[pdCurrentId];
  const notes = document.getElementById('pd-call-notes').value.trim();
  if(!notes){ alert('Add some notes before logging the call.'); return; }
  const stamp = nowStamp();
  p.activity.unshift({ ts: stamp, by: CURRENT_USER.name, type:'call', text: notes });
  document.getElementById('pd-call-notes').value = '';
  bumpProspectContact(p, pdCurrentId);
}
function archiveProspect(id, p){
  const card = document.querySelector(`.prospect-card[data-id="${id}"]`);
  if(card) card.remove();
  const stamp = new Date().toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
  const nextEmail = new Date(); nextEmail.setDate(nextEmail.getDate()+90);
  const nextEmailStamp = nextEmail.toLocaleDateString('en-GB', {day:'2-digit', month:'short', year:'numeric'});
  const tbody = document.getElementById('archived-leads-body');
  const row = document.createElement('tr');
  row.innerHTML = `<td><b>${p.name}</b></td><td>${p.company}</td><td>${p.contacts} of 7</td><td>${stamp}</td><td>${nextEmailStamp}</td><td><div class="row-actions"><div class="ra-mini">↺</div></div></td>`;
  tbody.appendChild(row);
  closeProspectDetail();
  updateFunnelCounts();
  alert(`${p.name} hit 7 contacts with no conversion and has been self-archived. Next auto-email: ${nextEmailStamp}.`);
}

// ===== Auto Email Tool =====
let aeTemplateCount = 4;
function createEmailTemplate(){
  const name = document.getElementById('ae-name').value.trim();
  const trigger = document.getElementById('ae-trigger').value;
  const subject = document.getElementById('ae-subject').value.trim();
  if(!name || !subject){ alert('Give the template a name and a subject line.'); return; }
  aeTemplateCount++;
  const tbody = document.getElementById('ae-template-body');
  const row = document.createElement('tr');
  const audience = trigger.includes('Archived') ? 'Archived Leads' : (trigger.includes('Trial') ? 'Trial Users' : (trigger.includes('Customers') ? 'Active Customers' : 'Custom'));
  row.innerHTML = `<td><b>${name}</b></td><td>${trigger.replace(/ — .*/,'')}</td><td>${audience}</td><td><span class="prod-pill high">Active</span></td><td>—</td><td><div class="row-actions"><div class="ra-mini">✎</div></div></td>`;
  tbody.appendChild(row);
  document.getElementById('ae-template-count').textContent = aeTemplateCount;
  ['ae-name','ae-subject','ae-body'].forEach(id=>document.getElementById(id).value='');
}

// ===== Sales Calendar & Weekly Planning =====
let acceptedMissionCount = 0;
// ===== Shared email list rendering (Sent Emails + My Inbox) =====
const INBOX_EMAILS = [
  { from:'Tom Reilly', fromEmail:'tom@reillyspub.com', subject:"Re: DONE pricing for Reilly's Pub Co", body:"Thanks for this! Can we hop on a call Thursday to go over the numbers?", date:'13 Aug 2026, 16:20' },
  { from:'Sara Novak', fromEmail:'sara@novakhotels.com', subject:'Question about brands', body:'Quick question — can each brand have its own custom app, or is that account-wide?', date:'11 Aug 2026, 13:45' }
];
function renderEmailRow(e, isInbox){
  const initials = (isInbox ? e.from : e.from).split(' ').map(w=>w[0]).slice(0,2).join('').toUpperCase();
  const topLine = isInbox
    ? `<b>${e.from}</b>`
    : `<b>${e.from}</b><span class="email-arrow">→</span><span>${e.to}</span>`;
  return `<div class="email-row" onclick="toggleEmailExpand(this)">
    <div class="email-row-main">
      <div class="email-avatar">${initials}</div>
      <div class="email-row-text">
        <div class="email-row-top">${topLine}<span class="email-date">${e.date}</span></div>
        <div class="email-subject">${e.subject}</div>
        <div class="email-preview">${e.body}</div>
      </div>
    </div>
    <div class="email-row-full" style="display:none;"><p>${e.body}</p></div>
  </div>`;
}
function toggleEmailExpand(row){
  const full = row.querySelector('.email-row-full');
  const preview = row.querySelector('.email-preview');
  const showing = full.style.display === 'block';
  full.style.display = showing ? 'none' : 'block';
  preview.style.display = showing ? 'block' : 'none';
}
function renderSentEmailsFolder(){
  const list = document.getElementById('sent-emails-list');
  if(list) list.innerHTML = EMAILS_SENT.map(e=>renderEmailRow(e, false)).join('');
  const countEl = document.getElementById('se-total-count');
  if(countEl) countEl.textContent = EMAILS_SENT.length;
}
function renderInboxFolder(folder){
  const list = document.getElementById('inbox-email-list');
  if(!list) return;
  if(folder === 'inbox'){
    list.innerHTML = INBOX_EMAILS.map(e=>renderEmailRow(e, true)).join('');
  } else {
    // Every email sent from any prospect's tag shows here — that's the whole point of a shared team inbox
    list.innerHTML = EMAILS_SENT.map(e=>renderEmailRow(e, false)).join('');
  }
  const sentCountEl = document.getElementById('inbox-sent-count');
  if(sentCountEl) sentCountEl.textContent = EMAILS_SENT.length;
  const inboxCountEl = document.getElementById('inbox-count');
  if(inboxCountEl) inboxCountEl.textContent = INBOX_EMAILS.length;
}
function showInboxFolder(el, folder){
  document.querySelectorAll('.inbox-folder').forEach(f=>f.classList.remove('active'));
  el.classList.add('active');
  document.getElementById('inbox-folder-title').textContent = folder === 'inbox' ? 'Inbox' : 'Sent';
  renderInboxFolder(folder);
}
renderSentEmailsFolder();
renderInboxFolder('inbox');

// ===== Marketing Team =====
const MKT_ROLE_ACCESS = {
  'Super Admin': ['Full Marketing tab', 'Create other Marketing team members', 'Sent Emails — all reps', 'Referral Codes &amp; In-Feed Ads'],
  'Sales Manager': ['Full Marketing tab', 'Sent Emails — all reps', 'Cannot create team members'],
  'Sales Executive': ['Marketing tab — own prospects only', 'Own Sent Emails / Inbox only']
};
function setMktRole(el){
  document.querySelectorAll('#mt-role-row .role-opt').forEach(o=>o.classList.remove('active'));
  el.classList.add('active');
  const role = el.dataset.role;
  document.querySelector('#mt-access-preview h5').textContent = 'Access as '+role;
  document.getElementById('mt-access-list').innerHTML = (MKT_ROLE_ACCESS[role]||[]).map(a=>`<div class="access-item-acc"><div class="chk">✓</div>${a}</div>`).join('');
}
let mtCount = 2;
function createMarketingTeamMember(){
  const first = document.getElementById('mt-first').value.trim();
  const last = document.getElementById('mt-last').value.trim();
  const email = document.getElementById('mt-email').value.trim();
  const username = document.getElementById('mt-username').value.trim();
  const roleEl = document.querySelector('#mt-role-row .role-opt.active');
  const role = roleEl ? roleEl.dataset.role : 'Sales Executive';
  if(!first || !email || !username){ alert('First name, email, and username are required.'); return; }
  const extras = Array.from(document.querySelectorAll('.mt-extra-grid input:checked')).map(c=>c.value);
  const badgeClass = role === 'Super Admin' ? 'superadmin' : (role === 'Sales Manager' ? 'manager' : 'exec');
  mtCount++;
  const tbody = document.getElementById('mt-table-body');
  const row = document.createElement('tr');
  row.innerHTML = `<td><b>${first} ${last}</b></td><td>${email}</td><td>${username}</td><td><span class="mkt-role-badge ${badgeClass}">${role}</span></td><td>${extras.length ? extras.join(', ') : '—'}</td><td><span class="prod-pill high">Active</span></td><td><div class="row-actions"><div class="ra-mini">✎</div></div></td>`;
  tbody.appendChild(row);
  ['mt-first','mt-last','mt-email','mt-phone','mt-username','mt-password'].forEach(id=>document.getElementById(id).value='');
  document.querySelectorAll('.mt-extra-grid input').forEach(c=>c.checked=false);
}

function acceptMission(el){
  const card = el.closest('.mission-card');
  card.classList.add('accepted');
  card.querySelector('.mission-actions').innerHTML = '<span class="ms-act accepted-label">✓ On your calendar</span>';
  acceptedMissionCount++;
  const countEl = document.getElementById('cal-accepted-count');
  if(countEl) countEl.textContent = acceptedMissionCount;
}
const WP_DAYS = ['mon','tue','wed','thu','fri'];
const WP_DAY_LABELS = { mon:'Mon', tue:'Tue', wed:'Wed', thu:'Thu', fri:'Fri' };
function openWeeklyPlanning(){
  const list = document.getElementById('wp-prospect-list');
  let html = '';
  let dayIdx = 0;
  Object.keys(PROSPECTS_STATE).forEach(id=>{
    if(id === 'p8') return; // already converted, nothing to plan
    const p = PROSPECTS_STATE[id];
    const suggestedDay = WP_DAYS[dayIdx % WP_DAYS.length];
    dayIdx++;
    const suggestedTime = p.temp === 'hot' ? '09:00' : (p.temp === 'solid' ? '11:00' : '14:00');
    const tempIcon = p.temp === 'hot' ? '🔥' : (p.temp === 'solid' ? '✅' : '🕐');
    html += `<div class="wp-row" data-id="${id}">
      <span class="wp-name">${tempIcon} ${p.name}</span>
      <select class="field-select wp-day">${WP_DAYS.map(d=>`<option value="${d}" ${d===suggestedDay?'selected':''}>${WP_DAY_LABELS[d]}</option>`).join('')}</select>
      <input class="field-input wp-time" type="time" value="${suggestedTime}">
    </div>`;
  });
  list.innerHTML = html;
  document.getElementById('modal-weeklyplanning').classList.add('open');
}
function closeWeeklyPlanning(){ document.getElementById('modal-weeklyplanning').classList.remove('open'); }
document.getElementById('modal-weeklyplanning')?.addEventListener('click', e=>{ if(e.target.id==='modal-weeklyplanning') closeWeeklyPlanning(); });
function confirmWeeklyPlan(){
  document.querySelectorAll('.wp-row').forEach(row=>{
    const id = row.dataset.id;
    const p = PROSPECTS_STATE[id];
    const day = row.querySelector('.wp-day').value;
    const time = row.querySelector('.wp-time').value;
    const col = document.getElementById('cal-day-'+day);
    if(!col || !p) return;
    const card = document.createElement('div');
    card.className = 'mission-card '+p.temp+' accepted';
    card.innerHTML = `<div class="mission-top"><b>${p.name}</b><span class="mission-time">${time}</span></div><span class="mission-action">📞 Outreach — planned this week</span><div class="mission-actions"><span class="ms-act accepted-label">✓ On your calendar</span></div>`;
    col.appendChild(card);
    acceptedMissionCount++;
  });
  const countEl = document.getElementById('cal-accepted-count');
  if(countEl) countEl.textContent = acceptedMissionCount;
  closeWeeklyPlanning();
  alert('This week is planned — check your Sales Calendar.');
}

// ===== In-Feed Ads =====
document.querySelectorAll('#ad-audience-row .role-opt').forEach(opt=>{
  opt.addEventListener('click', ()=>{
    document.querySelectorAll('#ad-audience-row .role-opt').forEach(o=>o.classList.remove('active'));
    opt.classList.add('active');
  });
});
function updateAdPreview(){
  const titleEl = document.getElementById('ad-title');
  const descEl = document.getElementById('ad-desc');
  const priceEl = document.getElementById('ad-price');
  const productEl = document.getElementById('ad-product');
  document.getElementById('ad-preview-title').textContent = titleEl?.value.trim() || 'Untitled offer';
  document.getElementById('ad-preview-desc').textContent = descEl?.value.trim() || 'Your offer description appears here.';
  const listPrice = productEl ? parseInt(productEl.value) || 0 : 0;
  const specialPrice = priceEl?.value ? parseInt(priceEl.value) : listPrice;
  document.getElementById('ad-preview-price').textContent = specialPrice > 0 ? '$'+specialPrice.toLocaleString() : 'Free';
}
function launchAd(){
  const title = document.getElementById('ad-title').value.trim();
  if(!title){ alert('Give the ad a title.'); return; }
  const tbody = document.getElementById('ad-performance-body');
  const row = document.createElement('tr');
  row.innerHTML = `<td><b>${title}</b></td><td><span class="prod-pill high">Active</span></td><td>0</td><td>0</td><td>0</td><td>$0</td><td><div class="row-actions"><div class="ra-mini">⏸</div></div></td>`;
  tbody.prepend(row);
  alert('Ad launched — it will now appear in the selected audience\'s feed.');
  document.getElementById('ad-title').value = ''; document.getElementById('ad-desc').value = ''; document.getElementById('ad-price').value = '';
  updateAdPreview();
}

// ===== Referral Codes =====
let rcCount = 3;
function createReferralCode(){
  const person = document.getElementById('rc-person').value.trim();
  const code = document.getElementById('rc-code').value.trim().toUpperCase();
  const rewardSelect = document.getElementById('rc-reward');
  const rewardLabel = rewardSelect.options[rewardSelect.selectedIndex].value;
  if(!person || !code){ alert('Both a name and a code are required.'); return; }
  rcCount++;
  const tbody = document.getElementById('rc-table-body');
  const row = document.createElement('tr');
  row.innerHTML = `<td><b>${code}</b></td><td>${person}</td><td>${rewardLabel}</td><td>0</td><td><span class="prod-pill high">Active</span></td><td><div class="row-actions"><div class="ra-mini danger">🗑</div></div></td>`;
  tbody.appendChild(row);
  const countEl = document.getElementById('rc-active-count');
  if(countEl) countEl.textContent = rcCount;
  document.getElementById('rc-person').value = ''; document.getElementById('rc-code').value = '';
}

function openAddMember(){ document.getElementById('modal-addmember').classList.add('open'); updateAccessPreviewAcc('Admin'); }
function closeAddMember(){ document.getElementById('modal-addmember').classList.remove('open'); }
document.getElementById('modal-addmember').addEventListener('click', e=>{ if(e.target.id==='modal-addmember') closeAddMember(); });

const ROLE_ACCESS_ACC = {
  'Super Admin': ['Dashboard & Tasks','Team Accounts','Access & Permissions','Accounts / Brands / Locations','Roles & Permission','Marketing','Payments'],
  'Admin': ['Dashboard & Tasks','Team Accounts (view)','Accounts / Brands / Locations','Marketing'],
  'Developer': ['Dashboard & Tasks','Weekly Meeting','Time Off','Live Help']
};
const ALL_AREAS_ACC = ['Dashboard & Tasks','Team Accounts','Access & Permissions','Weekly Meeting','Time Off','Live Help','Accounts / Brands / Locations','Roles & Permission','Marketing','Payments'];

// function setRole(el, roleName){
//   document.querySelectorAll('.role-opt').forEach(o=>o.classList.remove('active'));
//   el.classList.add('active');
//   updateAccessPreviewAcc(roleName);
// }

function setRole(el, roleName) {

    document.querySelectorAll('.role-opt')
        .forEach(o => o.classList.remove('active'));

    el.classList.add('active');

    // Keep your existing access preview functionality
    updateAccessPreviewAcc(roleName);

    // Convert role label to backend role value
    const roleMap = {
        'Super Admin': 'SUPER_ADMIN',
        'Admin': 'ADMIN',
        'Developer': 'DEVELOPER'
    };

    const selectedRole = roleMap[roleName];

    // Store selected role for API submission
    document.getElementById('ta-new-role').value = selectedRole;

    
}
function updateAccessPreviewAcc(roleName){
  document.querySelector('#access-preview-acc h5').textContent = 'Access as ' + roleName;
  const granted = ROLE_ACCESS_ACC[roleName] || [];
  const list = document.getElementById('access-list-acc');
  list.innerHTML = ALL_AREAS_ACC.map(area=>{
    const has = granted.includes(area);
    return `<div class="access-item-acc ${has?'':'denied'}"><div class="chk">${has?'✓':''}</div>${area}</div>`;
  }).join('');
}

// ===== Access & Permissions matrix =====
function highlightPermCol(el, idx){
  const already = el.classList.contains('col-highlight');
  document.querySelectorAll('#perm-matrix-table th').forEach(th=>th.classList.remove('col-highlight'));
  document.querySelectorAll('#perm-matrix-table td, #perm-matrix-table th').forEach(c=>c.classList.remove('col-dim'));
  if(already) return;
  el.classList.add('col-highlight');
  document.querySelectorAll('#perm-matrix-body tr').forEach(row=>{
    if(row.classList.contains('matrix-cat-hdr')) return;
    row.querySelectorAll('td').forEach((td,i)=>{ if(i !== 0 && i !== idx) td.classList.add('col-dim'); });
  });
  document.querySelectorAll('#perm-matrix-table thead th').forEach((th,i)=>{ if(i !== 0 && i !== idx) th.classList.add('col-dim'); });
}
document.querySelectorAll('#perm-matrix-body tr:not(.matrix-cat-hdr) td:not(.area-cell)').forEach(td=>{
  const v = td.textContent.trim();
  td.innerHTML = v === '1' ? '<span class="perm-chk on">✓</span>' : '<span class="perm-chk off"></span>';
});

setInterval(function () {

    

}, 60000);

// ======================================
// SUBMIT CREATE ITEM
// ======================================

async function submitCreateItem() {

    const title = document.getElementById('citem-title').value.trim();

    const description = document.getElementById('citem-description').value.trim();

    const category = getSelectedCategory();

    if (!category) {
        showWarning('Please select a category.');
        return;
    }

    if (!title) {
        showWarning('Please enter Page / Feature referenced.');
        document.getElementById('citem-title').focus();
        return;
    }

    const formData = new FormData();

    formData.append('category', category);
    formData.append('title', title);
    formData.append('description', description);

    if (selectedAssignedUser) {
        formData.append('assigned', selectedAssignedUser.id);
    }

    selectedImageFiles.forEach(file => {
        formData.append('images', file);
    });

    if (selectedVideoFile) {
        formData.append('video', selectedVideoFile);
    }

    const csrfToken = document.querySelector(
        '#modal-createitem [name="csrfmiddlewaretoken"]'
    ).value;

    const button = document.querySelector(
        '#modal-createitem .send-btn'
    );

    const originalText = button.textContent;

    try {

        button.disabled = true;
        button.textContent = 'Creating...';

        const response = await fetch('/taskmanager/api/create-item/', {

            method: 'POST',

            headers: {
                'X-CSRFToken': csrfToken
            },

            body: formData

        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || 'Unable to create item.');
        }

        showSuccess(data.message);

        closeCreateItem();

        resetCreateItemForm();

        await loadMyTasks();

        showSuccess('Your task has been created successfully!');

        console.log('Created item:', data.item);

        // We'll refresh the Task Manager list here in the next stage.

    } catch (error) {

        showError(error.message);

        console.error('Create item error:', error);

    } finally {

        button.disabled = false;
        button.textContent = originalText;
    }
}

function initializeAttendance() {

    const attendanceElement = document.getElementById('attendance-data');

    if (!attendanceElement) return;

    const attendance = JSON.parse(attendanceElement.textContent);

    const btn = document.getElementById('clock-btn');
    const dot = document.getElementById('clock-dot');
    const label = document.getElementById('clock-label');
    const overlay = document.getElementById('lock-overlay');

    if (attendance.is_clocked_in && attendance.clock_in) {

        clockedIn = true;

        const clockInTime = new Date(attendance.clock_in).getTime();

        // Calculate elapsed time from database timestamp
        sessionSeconds = Math.max(
            0,
            Math.floor((Date.now() - clockInTime) / 1000)
        );

        // Update UI
        btn.textContent = 'Clock Out';
        btn.classList.remove('in');
        btn.classList.add('out');

        dot.classList.add('on');
        label.textContent = 'Clocked In';

        overlay?.classList.add('unlocked');

        // Display current elapsed time
        document.getElementById('session-timer').textContent =
            formatTime(sessionSeconds);

        // Continue timer
        if (sessionInterval) {
            clearInterval(sessionInterval);
        }

        sessionInterval = setInterval(() => {

            sessionSeconds++;

            document.getElementById('session-timer').textContent =
                formatTime(sessionSeconds);

        }, 1000);

    } else {

        clockedIn = false;

        btn.textContent = 'Clock In';
        btn.classList.remove('out');
        btn.classList.add('in');

        dot.classList.remove('on');
        label.textContent = 'Clocked Out';

        overlay?.classList.remove('unlocked');

        document.getElementById('session-timer').textContent = '00:00:00';
    }
}

function formatTodayTotal(seconds) {
    seconds = Math.max(0, parseInt(seconds || 0));

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);

    return hours + 'h ' + String(minutes).padStart(2, '0') + 'm';
}

function updateTodayTotal(seconds) {
    const element = document.getElementById('today-total');

    if (element) {
        element.textContent = formatTodayTotal(seconds);
    }
}

let todayTotalSeconds = JSON.parse(
    document.getElementById('today-total-data').textContent
);

updateTodayTotal(todayTotalSeconds);

document.addEventListener('DOMContentLoaded', initializeAttendance);

function showSuccess(message, title = 'Success!') {
    Swal.fire({
        icon: 'success',
        title: title,
        text: message,
        confirmButtonText: 'Great!',
        confirmButtonColor: '#2563eb',
        customClass: {
            popup: 'done-swal-popup',
            confirmButton: 'done-swal-button'
        }
    });
}

function showError(message, title = 'Oops!') {
    Swal.fire({
        icon: 'error',
        title: title,
        text: message,
        confirmButtonText: 'Okay',
        confirmButtonColor: '#dc3545',
        customClass: {
            popup: 'done-swal-popup',
            confirmButton: 'done-swal-button'
        }
    });
}

function showWarning(message, title = 'Are you sure?') {
    Swal.fire({
        icon: 'warning',
        title: title,
        text: message,
        confirmButtonText: 'Okay',
        confirmButtonColor: '#f59e0b'
    });
}

function showInfo(message, title = 'Information') {
    Swal.fire({
        icon: 'info',
        title: title,
        text: message,
        confirmButtonText: 'Got it',
        confirmButtonColor: '#2563eb'
    });
}

async function loadMyTasks() {

    const categories = [
        'ticket',
        'instant',
        'development',
        'future'
    ];

    try {

        const response = await fetch('/taskmanager/api/my-tasks/');
        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to load tasks.');
        }

        categories.forEach(category => {

            const container = document.getElementById('tasks-' + category);
            const count = document.getElementById('count-' + category);

            const tasks = data.results[category] || [];

            count.textContent = data.counts[category] || 0;

            if (!tasks.length) {
                container.innerHTML = `
                    <div class="ts-empty-note">
                        No tasks available
                    </div>
                `;
                return;
            }

            container.innerHTML = tasks.map(task => {

                let tagClass = 'self';
                let tagText = task.is_self_opened
                    ? 'Self-opened · ' + task.created_by
                    : 'Assigned · ' + task.assigned_to;

                if (task.status === 0) {
                    tagClass = 'urgent';
                } else if (task.status === 1) {
                    tagClass = 'sprint';
                }

                const statusLabels = {
                        0: 'Open',
                        1: 'In Progress',
                        2: 'Done',
                        5: 'Verified',
                        3: 'Completed'
                    };

                    const statusClasses = {
                        0: 'open',
                        1: 'in-progress',
                        2: 'done',
                        5: 'verified',
                        3: 'completed'
                    };

                    const taskStatus = Number(task.status);

                    const statusBadge = `
                        <span class="task-status-badge ${
                            statusClasses[taskStatus] || 'open'
                        }">
                            ${escapeTaskHTML(
                                task.status_label || statusLabels[taskStatus] || 'Unknown'
                            )}
                        </span>
                    `;

                    const isTaskCompleted = [2, 3, 5].includes(taskStatus);

                    const timerButton = isTaskCompleted
                        ? ''
                        : `
                            <div class="task-play"
                                data-task-id="${task.id}"
                                onclick="toggleTaskTimer(${task.id})">
                                ▶
                            </div>
                        `;

                return `
                    <div class="task-card ${getTaskCardClass(category)}">

                        <div class="task-title" onclick="openTaskWorkspace(${task.id})" style="cursor:pointer;">
                            ${escapeTaskHTML(task.title)}
                        </div>

                        ${statusBadge}

                        <div class="task-meta-row">

                            <span class="task-tag ${tagClass}">
                                ${escapeTaskHTML(tagText)}
                            </span>

                            ${timerButton}

                            <div class="task-timer"
                                id="task-timer-${task.id}">
                            </div>

                        </div>

                    </div>
                `;

            }).join('');

        });

    } catch (error) {

        console.error('My Tasks Error:', error);

        showError('Unable to load your tasks.');
    }
}


function getTaskCardClass(category) {

    const classes = {
        ticket: 'ticket',
        instant: 'instant',
        development: 'dev',
        future: 'future'
    };

    return classes[category] || '';
}


function escapeTaskHTML(value) {

    return String(value || '').replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    })[char]);
}
async function viewTaskItem(id) {

    Swal.fire({
        title: 'Loading task...',
        allowOutsideClick: false,
        didOpen: () => Swal.showLoading()
    });

    try {

        const response = await fetch(
            `/taskmanager/api/task/${id}/`
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to load task.');
        }

        const task = data.result;

        const imagesHTML = (task.images || []).map(url => `
            <a href="${escapeTaskHTML(url)}"
               target="_blank"
               rel="noopener">
                <img src="${escapeTaskHTML(url)}"
                     class="task-detail-image"
                     alt="Task screenshot">
            </a>
        `).join('');

        const videoHTML = task.video ? `
            <div class="task-detail-section">
                <h4>Video</h4>
                <video controls preload="metadata"
                       class="task-detail-video">
                    <source src="${escapeTaskHTML(task.video)}">
                    Your browser does not support video playback.
                </video>
            </div>
        ` : '';

        const html = `
            <div class="task-detail-content">

                <div class="task-detail-section">
                    <h4>Description</h4>
                    <p>${escapeTaskHTML(task.description || 'No description provided.')}</p>
                </div>

                <div class="task-detail-info">

                    <div>
                        <small>Created by</small>
                        <b>${escapeTaskHTML(task.created_by)}</b>
                    </div>

                    <div>
                        <small>Assigned to</small>
                        <b>${escapeTaskHTML(task.assigned_to)}</b>
                    </div>

                    <div>
                        <small>Status</small>
                        <b>${escapeTaskHTML(String(task.status))}</b>
                    </div>

                    <div>
                        <small>Created</small>
                        <b>${escapeTaskHTML(task.created)}</b>
                    </div>

                </div>

                ${imagesHTML ? `
                    <div class="task-detail-section">
                        <h4>Screenshots</h4>
                        <div class="task-detail-images">
                            ${imagesHTML}
                        </div>
                    </div>
                ` : ''}

                ${videoHTML}

            </div>
        `;

        Swal.fire({
            title: escapeTaskHTML(task.title),
            html: html,
            width: 700,
            confirmButtonText: 'Close',
            confirmButtonColor: '#b58b36',
            customClass: {
                popup: 'done-swal-popup',
                confirmButton: 'done-swal-button'
            }
        });

    } catch (error) {

        console.error(error);
        showError(error.message || 'Unable to load task details.');
    }
}
document.addEventListener('DOMContentLoaded', function() {
    loadMyTasks();
});

let activeTracking = null;
let taskTimerInterval = null;

function formatTaskTime(totalSeconds) {
    totalSeconds = Math.max(0, Math.floor(totalSeconds));

    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;

    return [
        String(hours).padStart(2, '0'),
        String(minutes).padStart(2, '0'),
        String(seconds).padStart(2, '0')
    ].join(':');
}

function getTaskCsrfToken() {
    const field = document.querySelector('[name=csrfmiddlewaretoken]');

    if (field) {
        return field.value;
    }

    const cookie = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='));

    return cookie ? decodeURIComponent(cookie.split('=')[1]) : '';
}

function updateTaskTimerUI() {
    document.querySelectorAll('.task-play[data-task-id]').forEach(button => {
        const taskId = parseInt(button.dataset.taskId, 10);
        const isRunning = activeTracking &&
            activeTracking.dev_id === taskId;

        button.classList.toggle('active', !!isRunning);
        button.textContent = isRunning ? 'Ⅱ' : '▶';
        button.title = isRunning ? 'Pause task' : 'Start / Resume task';

        const timer = document.getElementById('task-timer-' + taskId);

        if (timer) {
            timer.textContent = isRunning
                ? formatTaskTime(getCurrentElapsedSeconds())
                : '';
        }
    });

    const activeName = document.getElementById('active-task-name');

    if (activeName) {
        activeName.textContent = activeTracking
            ? activeTracking.title
            : 'No task selected';
    }
}

function getCurrentElapsedSeconds() {
    if (!activeTracking) return 0;

    const extraSeconds = Math.floor(
        (Date.now() - activeTracking.startedAtMs) / 1000
    );

    return activeTracking.elapsedSeconds + Math.max(0, extraSeconds);
}

function startTaskTimerDisplay() {
    if (taskTimerInterval) {
        clearInterval(taskTimerInterval);
    }

    taskTimerInterval = setInterval(updateTaskTimerUI, 1000);
    updateTaskTimerUI();
}

async function sendTrackingAction(devId, action) {
    const formData = new FormData();

    formData.append('dev_id', devId);
    formData.append('action', action);

    const response = await fetch(
        '/taskmanager/api/tracking/action/',
        {
            method: 'POST',
            headers: {
                'X-CSRFToken': getTaskCsrfToken()
            },
            body: formData,
            credentials: 'same-origin'
        }
    );

    const data = await response.json();

    if (!response.ok || !data.status) {
        throw new Error(data.message || 'Unable to update task timer.');
    }

    return data;
}


const TASK_HEARTBEAT_INTERVAL = 60 * 1000;


let taskHeartbeatInterval = null;
let lastTaskUserActivity = Date.now();


function resetTaskIdleTimeout() {

    lastTaskUserActivity = Date.now();

    if (!activeTracking || taskPauseInProgress) {
        return;
    }

    clearTimeout(taskIdleTimeout);

    taskIdleTimeout = setTimeout(async function () {

        if (!activeTracking || taskPauseInProgress) {
            return;
        }

        taskPauseInProgress = true;

        try {
            await sendTrackingAction(
                activeTracking.dev_id,
                'pause'
            );

            activeTracking = null;
            updateTaskTimerUI();

        } catch (error) {
            console.error('Automatic pause failed:', error);
        } finally {
            taskPauseInProgress = false;
        }

    }, TASK_IDLE_TIMEOUT);
}


function startTaskHeartbeat() {

    clearInterval(taskHeartbeatInterval);

    taskHeartbeatInterval = setInterval(async function () {

        if (!activeTracking || taskPauseInProgress) {
            return;
        }

        // Send heartbeat only if user was recently active.
        if (Date.now() - lastTaskUserActivity > 60000) {
            return;
        }

        try {

            const data = await sendTrackingAction(
                activeTracking.dev_id,
                'heartbeat'
            );

            // Automatically paused by backend
            if (data.tracking_status === 'PAUSED') {

                activeTracking = null;

                clearTimeout(taskIdleTimeout);

                updateTaskTimerUI();
            }

        } catch (error) {

            console.error('Task heartbeat failed:', error);

        }

    }, TASK_HEARTBEAT_INTERVAL);
}


// Detect genuine user activity.
[
    'mousemove',
    'mousedown',
    'keydown',
    'scroll',
    'touchstart',
    'click'
].forEach(function (eventName) {

    document.addEventListener(
        eventName,
        resetTaskIdleTimeout,
        { passive: true }
    );

});

startTaskHeartbeat();


async function pauseTaskOnIdle() {

    if (!activeTracking || taskPauseInProgress) {
        return;
    }

    taskPauseInProgress = true;

    const devId = activeTracking.dev_id;

    try {

        await sendTrackingAction(devId, 'pause');

        activeTracking = null;

        updateTaskTimerUI();

        showError(
            'Task timer automatically paused due to 30 minutes of inactivity.'
        );

    } catch (error) {

        console.error('Automatic timer pause failed:', error);

    } finally {

        taskPauseInProgress = false;
        clearTimeout(taskIdleTimeout);
        taskIdleTimeout = null;
    }
}



const TASK_IDLE_TIMEOUT = 30 * 60 * 1000; // 30 minutes

let taskIdleTimeout = null;
let taskPauseInProgress = false;

async function toggleTaskTimer(devId) {

    devId = parseInt(devId, 10);

    if (!devId || taskPauseInProgress) {
        return;
    }

    try {

        // =====================================
        // PAUSE CURRENT TASK
        // =====================================

        if (activeTracking && activeTracking.dev_id === devId) {

            taskPauseInProgress = true;

            await sendTrackingAction(devId, 'pause');

            activeTracking = null;

            clearTimeout(taskIdleTimeout);

            updateTaskTimerUI();

            return;
        }

        // =====================================
        // START / RESUME TASK
        // =====================================

        const data = await sendTrackingAction(devId, 'start');

        if (!data.status) {
            throw new Error(data.message || 'Unable to start task timer.');
        }

        // Backend automatically stops the previous running task.
        activeTracking = {
            dev_id: devId,
            title: data.title || getTaskTitle(devId),
            elapsedSeconds: parseInt(data.elapsed_seconds || 0, 10),
            startedAtMs: Date.now()
        };

        // Reset inactivity tracking.
        lastTaskUserActivity = Date.now();

        clearTimeout(taskIdleTimeout);

        resetTaskIdleTimeout();

        // Start heartbeat if not already running.
        startTaskHeartbeat();

        updateTaskTimerUI();

    } catch (error) {

        console.error('Task timer error:', error);

        showError(error.message || 'Unable to update task timer.');

    } finally {

        taskPauseInProgress = false;

    }
}

function getTaskTitle(devId) {
    const card = document.querySelector(
        '.task-play[data-task-id="' + devId + '"]'
    );

    const title = card?.closest('.task-card')?.querySelector('.task-title');

    return title ? title.textContent.trim() : 'Task';
}

async function restoreCurrentTaskTimer() {
    try {
        const response = await fetch(
            '/taskmanager/api/tracking/current/',
            {
                credentials: 'same-origin'
            }
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error('Unable to restore task timer.');
        }

        if (data.running && data.result) {
            activeTracking = {
                dev_id: parseInt(data.result.dev_id, 10),
                title: data.result.title,
                elapsedSeconds: data.result.elapsed_seconds || 0,
                startedAtMs: Date.now()
            };
        } else {
            activeTracking = null;
        }

        startTaskTimerDisplay();

    } catch (error) {
        console.error('Timer restore error:', error);
    }
}

document.addEventListener('DOMContentLoaded', function () {
    restoreCurrentTaskTimer();
});

function closeTaskWorkspace() {
    document.getElementById('modal-task-workspace')
        .classList.remove('open');
}

let currentWorkspaceTaskId = null;
let currentWorkspaceData = null;

// ---------------------------------------
// Helpers
// ---------------------------------------

function twEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    })[char]);
}

function twFormatDate(value) {
    if (!value) return '—';

    const date = new Date(value);

    if (isNaN(date.getTime())) return '—';

    return date.toLocaleString();
}

function twFormatDuration(seconds) {
    seconds = Math.max(0, Number(seconds) || 0);

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const remaining = Math.floor(seconds % 60);

    return [
        String(hours).padStart(2, '0'),
        String(minutes).padStart(2, '0'),
        String(remaining).padStart(2, '0')
    ].join(':');
}

function twCsrfToken() {
    const input = document.querySelector(
        '[name=csrfmiddlewaretoken]'
    );

    if (input) return input.value;

    const match = document.cookie.match(
        /(?:^|;\s*)csrftoken=([^;]+)/
    );

    return match ? decodeURIComponent(match[1]) : '';
}

async function twFetch(url, options = {}) {

    const response = await fetch(url, {
        credentials: 'same-origin',
        ...options,
        headers: {
            ...(options.headers || {})
        }
    });

    const data = await response.json();

    if (!response.ok || !data.status) {
        throw new Error(
            data.message || 'Unable to process request.'
        );
    }

    return data;
}


// ---------------------------------------
// Open Task Workspace
// ---------------------------------------

async function openTaskWorkspace(devId) {

    currentWorkspaceTaskId = devId;
    currentWorkspaceData = null;

    const modal = document.getElementById(
        'modal-task-workspace'
    );

    modal.classList.add('open');

    document.getElementById('tw-title').textContent =
        'Loading task...';

    document.getElementById('tw-description').textContent =
        'Loading...';

    showTaskWorkspaceTab('overview');

    try {

        const data = await twFetch(
            `/taskmanager/api/task-workspace/${devId}/`
        );

        currentWorkspaceData = data;

        renderTaskWorkspace(data);

    } catch (error) {

        document.getElementById('tw-title').textContent =
            'Unable to load task';

        document.getElementById('tw-description').textContent =
            error.message;

        if (typeof showError === 'function') {
            showError(error.message);
        } else {
            console.error(error);
        }
    }
}


// ---------------------------------------
// Render Task Details
// ---------------------------------------

function renderTaskWorkspace(data) {

    const task = data.task;

    document.getElementById('tw-title').textContent =
        task.title || 'Untitled Task';

    document.getElementById('tw-task-id').textContent =
        '#' + task.id;

    const categoryNames = {
        'INSTANT': 'Instant Fix',
        'DEVELOPMENT': 'Development',
        'FUTURE': 'Future',
        'BUG_FIXING': 'Task Ticket',
        'PROGRAMMING': 'Programming',
        'CUSTOMER_SERVICE': 'Customer Service',
        'SALES': 'Sales',
        'OTHER': 'Other'
    };

    document.getElementById('tw-category').textContent =
        categoryNames[task.type] || task.type || 'Task';

    document.getElementById('tw-creator').textContent =
        task.creator?.name || 'Unknown';

    document.getElementById('tw-assigned').textContent =
        task.assigned?.name || 'Not assigned';

    document.getElementById('tw-created').textContent =
        twFormatDate(task.created_at);

    document.getElementById('tw-updated').textContent =
        twFormatDate(task.updated_at);

    document.getElementById('tw-description').textContent =
        task.description || 'No description available.';

    // Preserve existing legacy status values.
    const statusSelect = document.getElementById('tw-status');

    const existingOption = Array.from(
        statusSelect.options
    ).find(option => option.value === String(task.status));

    if (!existingOption) {
        const option = document.createElement('option');

        option.value = String(task.status);
        option.textContent = 'Current status (' + task.status + ')';

        statusSelect.appendChild(option);
    }

    statusSelect.value = String(task.status);

    renderWorkspaceAttachments(task);
    renderWorkspaceComments(data.comments || []);
    renderWorkspaceHistory(data.history || []);
    renderWorkspaceTracking(data.tracking || []);
}


// ---------------------------------------
// Attachments
// ---------------------------------------

function renderWorkspaceAttachments(task) {

    const container = document.getElementById(
        'tw-attachments'
    );

    const attachments = task.attachments || [];

    document.getElementById(
        'tw-attachment-count'
    ).textContent = attachments.length + ' files';

    if (!attachments.length) {

        container.innerHTML = `
            <div class="tw-empty">
                No screenshots available.
            </div>
        `;

    } else {

        container.innerHTML = attachments.map(file => `
            <a class="tw-attachment"
               href="${twEscape(file.url)}"
               target="_blank"
               rel="noopener noreferrer">

                <img src="${twEscape(file.url)}"
                     alt="${twEscape(file.name)}">

                <div class="tw-attachment-name">
                    ${twEscape(file.name)}
                </div>
            </a>
        `).join('');
    }

    const videoContainer = document.getElementById('tw-video');

    if (task.video) {

        videoContainer.innerHTML = `
            <div class="tw-section" style="margin-top:15px;">
                <h4>Task Video</h4>

                <video controls
                       preload="metadata"
                       style="width:100%;max-height:320px;border-radius:10px;">

                    <source src="${twEscape(task.video.url)}">

                    Your browser does not support video.
                </video>
            </div>
        `;

    } else {

        videoContainer.innerHTML = '';
    }
}


// ---------------------------------------
// Comments
// ---------------------------------------

function renderWorkspaceComments(comments) {

    const container = document.getElementById(
        'tw-comments-list'
    );

    document.getElementById(
        'tw-comment-count'
    ).textContent = comments.length;

    if (!comments.length) {

        container.innerHTML = `
            <div class="tw-empty">
                No comments yet.
            </div>
        `;

        return;
    }

    container.innerHTML = comments.map(comment => `
        <div class="tw-info-item">

            <div style="display:flex;justify-content:space-between;gap:10px;">
                <strong>${twEscape(comment.user_name)}</strong>

                <small style="color:var(--ink-400);">
                    ${twEscape(twFormatDate(comment.created_at))}
                </small>
            </div>

            <div style="margin-top:10px;white-space:pre-wrap;overflow-wrap:anywhere;">
                ${twEscape(comment.comment)}
            </div>

        </div>
    `).join('');
}


async function submitTaskComment() {

    if (!currentWorkspaceTaskId) return;

    const input = document.getElementById(
        'tw-comment-input'
    );

    const comment = input.value.trim();

    if (!comment) {

        if (typeof showWarning === 'function') {
            showWarning('Please enter a comment.');
        } else {
            alert('Please enter a comment.');
        }

        return;
    }

    const button = document.getElementById(
        'tw-comment-submit'
    );

    button.disabled = true;

    try {

        const formData = new FormData();

        formData.append('comment', comment);

        const data = await twFetch(
            `/taskmanager/api/task-workspace/${currentWorkspaceTaskId}/comments/`,
            {
                method: 'POST',
                headers: {
                    'X-CSRFToken': twCsrfToken()
                },
                body: formData
            }
        );

        input.value = '';

        // Reload so the new comment and activity appear.
        await openTaskWorkspace(currentWorkspaceTaskId);

        showTaskWorkspaceTab('comments');

        if (typeof showSuccess === 'function') {
            showSuccess(data.message);
        }

    } catch (error) {

        if (typeof showError === 'function') {
            showError(error.message);
        } else {
            alert(error.message);
        }

    } finally {

        button.disabled = false;
    }
}


// ---------------------------------------
// Activity History
// ---------------------------------------

function renderWorkspaceHistory(history) {

    const container = document.getElementById(
        'tw-history-list'
    );

    if (!history.length) {

        container.innerHTML = `
            <div class="tw-empty">
                No activity recorded yet.
            </div>
        `;

        return;
    }

    container.innerHTML = history.map(item => `
        <div class="tw-info-item">

            <div style="display:flex;justify-content:space-between;gap:10px;">
                <strong>
                    ${twEscape(
                        item.action.replaceAll('_', ' ')
                    )}
                </strong>

                <small style="color:var(--ink-400);">
                    ${twEscape(twFormatDate(item.created_at))}
                </small>
            </div>

            <div style="font-size:12px;margin-top:6px;">
                ${twEscape(item.description)}
            </div>

            <div style="font-size:11px;color:var(--ink-400);margin-top:6px;">
                By ${twEscape(item.user_name)}
            </div>

        </div>
    `).join('');
}


// ---------------------------------------
// Time Tracking
// ---------------------------------------

function renderWorkspaceTracking(tracking) {

    const container = document.getElementById(
        'tw-tracking-list'
    );

    let totalSeconds = 0;
    let currentSeconds = 0;

    tracking.forEach(session => {

        const elapsed = Number(session.elapsed_seconds) || 0;

        totalSeconds += elapsed;

        if (session.status === 'RUNNING') {
            currentSeconds += elapsed;
        }
    });

    document.getElementById(
        'tw-total-time'
    ).textContent = twFormatDuration(totalSeconds);

    document.getElementById(
        'tw-current-time'
    ).textContent = twFormatDuration(currentSeconds);

    if (!tracking.length) {

        container.innerHTML = `
            <div class="tw-empty">
                No tracking sessions available.
            </div>
        `;

        return;
    }

    container.innerHTML = tracking.map(session => `
        <div class="tw-info-item">

            <div style="display:flex;justify-content:space-between;gap:10px;">
                <strong>
                    ${twEscape(session.user_name || 'Unknown user')}
                </strong>

                <strong>
                    ${twEscape(session.status)}
                </strong>
            </div>

            <div style="font-family:monospace;font-size:18px;margin-top:10px;">
                ${twEscape(
                    twFormatDuration(session.elapsed_seconds)
                )}
            </div>

            <small style="color:var(--ink-400);">
                Started: ${twEscape(twFormatDate(session.created_at))}
            </small>

            ${
                session.ended_at
                ? `<small style="display:block;color:var(--ink-400);">
                       Ended: ${twEscape(twFormatDate(session.ended_at))}
                   </small>`
                : ''
            }

        </div>
    `).join('');
}


// ---------------------------------------
// Tabs
// ---------------------------------------

function showTaskWorkspaceTab(tab, button = null) {

    document.querySelectorAll('.tw-tab').forEach(item => {
        item.classList.toggle(
            'active',
            item.dataset.tab === tab
        );
    });

    document.querySelectorAll('.tw-panel').forEach(panel => {
        panel.classList.toggle(
            'active',
            panel.id === 'tw-panel-' + tab
        );
    });
}


// ---------------------------------------
// Update Task Status
// ---------------------------------------

async function saveTaskWorkspaceStatus() {

    if (!currentWorkspaceTaskId) return;

    const status = document.getElementById(
        'tw-status'
    ).value;

    const formData = new FormData();

    formData.append('status', status);

    try {

        const data = await twFetch(
            `/taskmanager/api/task-workspace/${currentWorkspaceTaskId}/status/`,
            {
                method: 'POST',
                headers: {
                    'X-CSRFToken': twCsrfToken()
                },
                body: formData
            }
        );

        await openTaskWorkspace(currentWorkspaceTaskId);

        showTaskWorkspaceTab('overview');

        if (typeof showSuccess === 'function') {
            showSuccess(data.message);
        }

        // Refresh existing board if its loader is available.
        if (typeof loadMyTasks === 'function') {
            loadMyTasks();
        }

    } catch (error) {

        if (typeof showError === 'function') {
            showError(error.message);
        } else {
            alert(error.message);
        }
    }
}


// ---------------------------------------
// Close Task Workspace
// ---------------------------------------

function closeTaskWorkspace() {

    document.getElementById(
        'modal-task-workspace'
    ).classList.remove('open');

    currentWorkspaceTaskId = null;
    currentWorkspaceData = null;
}

function loadTodayActivity() {

    fetch('/taskmanager/api/today-activity/', {
        method: 'GET',
        headers: {
            'X-Requested-With': 'XMLHttpRequest'
        },
        credentials: 'same-origin'
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Unable to load today activity');
        }

        return response.json();
    })
    .then(data => {

        if (!data.success) {
            console.error('Today activity API returned an error');
            return;
        }

        // Summary values
        document.getElementById('today-active-time').textContent =
            data.active_time;

        document.getElementById('today-untracked-time').textContent =
            data.untracked_time;

        document.getElementById('today-productivity').textContent =
            data.productivity + '%';

        // Currently tracking task
        const taskElement = document.getElementById('active-task-name');

        if (taskElement) {
            const task = data.current_task;

            taskElement.textContent = task
                ? (task.title || task.name || 'Task in progress')
                : 'No task selected';
        }

        // Hourly chart
        renderTodayActivityChart(data.chart || []);

    })
    .catch(error => {
        console.error('Today Activity Error:', error);
    });
}


function renderTodayActivityChart(chartData) {

    const chart = document.querySelector('.prod-chart');

    if (!chart) return;

    chart.innerHTML = '';

    const maxSeconds = Math.max(
        ...chartData.map(item => item.clocked_seconds || 0),
        1
    );

    const maxHeight = 84;

    chartData.forEach(item => {

        const active = Number(item.active_seconds || 0);
        const untracked = Number(item.untracked_seconds || 0);
        const total = active + untracked;

        const totalHeight = total > 0
            ? Math.max((total / maxSeconds) * maxHeight, 2)
            : 0;

        const activeHeight = total > 0
            ? (active / total) * totalHeight
            : 0;

        const untrackedHeight = totalHeight - activeHeight;

        const column = document.createElement('div');
        column.className = 'bar-col';

        const stack = document.createElement('div');
        stack.className = 'bar-stack';
        stack.style.height = totalHeight + 'px';

        // Active task time
        if (activeHeight > 0) {

            const activeBar = document.createElement('div');

            activeBar.className = 'bar active';
            activeBar.style.height = activeHeight + 'px';

            stack.appendChild(activeBar);
        }

        // Untracked time
        if (untrackedHeight > 0) {

            const untrackedBar = document.createElement('div');

            untrackedBar.className = 'bar low';
            untrackedBar.style.height = untrackedHeight + 'px';

            stack.appendChild(untrackedBar);
        }

        stack.title =
            item.label +
            ' | Active: ' + active + ' sec' +
            ' | Untracked: ' + untracked + ' sec';

        const label = document.createElement('span');
        label.className = 'bar-lbl';
        label.textContent = item.label;

        column.appendChild(stack);
        column.appendChild(label);

        chart.appendChild(column);
    });
}


// Initial load
document.addEventListener('DOMContentLoaded', function () {
    loadTodayActivity();
});

// Refresh every 60 seconds
setInterval(loadTodayActivity, 60000);



/* ==========================================
   DEVELOPMENT REPORT
========================================== */

(function () {

    const API_URL = '/taskmanager/api/development-report/';

    const elements = {
        teamHours: document.getElementById('devreport-team-hours'),
        tasksClosed: document.getElementById('devreport-tasks-closed'),
        productivity: document.getElementById('devreport-productivity'),
        activeToday: document.getElementById('devreport-active-today'),

        userFilter: document.getElementById('devreport-user-filter'),
        startDate: document.getElementById('devreport-start-date'),
        endDate: document.getElementById('devreport-end-date'),
        search: document.getElementById('devreport-search'),

        tableBody: document.getElementById('devreport-table-body')
    };

    let reportRows = [];
    let reportLoaded = false;
    let loading = false;
    let searchTimer = null;

    function escapeHTML(value) {
        return String(value ?? '').replace(/[&<>"']/g, function (char) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#039;'
            }[char];
        });
    }

    function showLoading() {
        elements.tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center">Loading report...</td>
            </tr>
        `;
    }

    function showError(message) {
        elements.tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="text-center">
                    ${escapeHTML(message)}
                </td>
            </tr>
        `;
    }

    function getProductivityClass(value) {
        if (value >= 80) return 'high';
        if (value >= 60) return 'mid';
        return 'low';
    }

    function renderKPIs(kpis) {

        elements.teamHours.textContent =
            `${Number(kpis.team_hours || 0).toFixed(1)}h`;

        elements.tasksClosed.textContent =
            Number(kpis.tasks_closed || 0);

        elements.productivity.textContent =
            `${Number(kpis.avg_productivity || 0).toFixed(1)}%`;

        elements.activeToday.textContent =
            `${Number(kpis.active_today || 0)}/${Number(kpis.team_size || 0)}`;
    }

    function renderTeamMembers(members) {

        const selectedValue = elements.userFilter.value;

        let options = '<option value="">All Team Members</option>';

        members.forEach(function (member) {
            options += `
                <option value="${escapeHTML(member.id)}">
                    ${escapeHTML(member.name)}
                </option>
            `;
        });

        elements.userFilter.innerHTML = options;

        // Keep selected member if still available.
        if (
            selectedValue &&
            members.some(member => String(member.id) === selectedValue)
        ) {
            elements.userFilter.value = selectedValue;
        }
    }

    function renderTable(rows) {

        if (!rows || rows.length === 0) {
            showError('No development report records found.');
            return;
        }

        let html = '';

        rows.forEach(function (row) {

            const productivity = Number(row.productivity || 0);
            const pillClass = getProductivityClass(productivity);

            html += `
                <tr>
                    <td>${escapeHTML(row.date)}</td>

                    <td>${escapeHTML(row.team_member)}</td>

                    <td>${escapeHTML(row.clock_in || '—')}</td>

                    <td>${escapeHTML(row.clock_out || '—')}</td>

                    <td>${escapeHTML(row.hours || '0h 00m')}</td>

                    <td>${Number(row.tasks_completed || 0)}</td>

                    <td>
                        <span class="prod-pill ${pillClass}">
                            ${productivity.toFixed(1)}%
                        </span>
                    </td>
                </tr>
            `;
        });

        elements.tableBody.innerHTML = html;
    }

    function applySearch() {

        const searchValue = elements.search.value
            .trim()
            .toLowerCase();

        if (!searchValue) {
            renderTable(reportRows);
            return;
        }

        // Search all displayed columns on the currently loaded rows.
        const filteredRows = reportRows.filter(function (row) {

            const searchableText = [
                row.date,
                row.team_member,
                row.clock_in,
                row.clock_out,
                row.hours,
                row.tasks_completed,
                row.productivity
            ].join(' ').toLowerCase();

            return searchableText.includes(searchValue);
        });

        renderTable(filteredRows);
    }

    async function loadDevelopmentReport() {

        if (loading) return;

        loading = true;
        showLoading();

        try {

            const params = new URLSearchParams();

            if (elements.startDate.value) {
                params.set('start_date', elements.startDate.value);
            }

            if (elements.endDate.value) {
                params.set('end_date', elements.endDate.value);
            }

            if (elements.userFilter.value) {
                params.set('user_id', elements.userFilter.value);
            }

            const url = `${API_URL}?${params.toString()}`;

            const response = await fetch(url, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json'
                }
            });

            const data = await response.json();

            if (!response.ok || !data.status) {
                throw new Error(
                    data.message || 'Unable to load development report.'
                );
            }

            // Update KPI cards.
            renderKPIs(data.kpis);

            // Populate team dropdown.
            renderTeamMembers(data.team_members || []);

            // Set default dates from API response on first load.
            if (!reportLoaded && data.date_range) {
                elements.startDate.value = data.date_range.start_date;
                elements.endDate.value = data.date_range.end_date;
            }

            reportRows = data.rows || [];

            reportLoaded = true;

            // Apply client-side search.
            applySearch();

        } catch (error) {

            console.error('Development Report Error:', error);

            showError(error.message || 'Something went wrong.');

        } finally {

            loading = false;
        }
    }

    // Date filters.
    elements.startDate.addEventListener('change', function () {

        if (
            elements.endDate.value &&
            this.value > elements.endDate.value
        ) {
            alert('Start date cannot be after end date.');
            this.value = '';
            return;
        }

        loadDevelopmentReport();
    });

    elements.endDate.addEventListener('change', function () {

        if (
            elements.startDate.value &&
            this.value < elements.startDate.value
        ) {
            alert('End date cannot be before start date.');
            this.value = '';
            return;
        }

        loadDevelopmentReport();
    });

    // Team member filter.
    elements.userFilter.addEventListener('change', function () {
        loadDevelopmentReport();
    });

    // Search without making another API request.
    elements.search.addEventListener('input', function () {

        clearTimeout(searchTimer);

        searchTimer = setTimeout(function () {
            applySearch();
        }, 250);

    });

    // Expose function so existing navigation can reload the report.
    window.loadDevelopmentReport = loadDevelopmentReport;

})();



/* ==========================================
   SUMMARY PAGE
========================================== */

(function () {

    const API_URL = '/taskmanager/api/summary/';

    let currentPeriod = 'daily';
    let summaryLoading = false;

    const el = {
        hours: document.getElementById('sstat-hours'),
        tasks: document.getElementById('sstat-tasks'),
        productivity: document.getElementById('sstat-prod'),
        fixes: document.getElementById('sstat-fixes'),

        hoursTrend: document.getElementById('sstat-hours-trend'),
        tasksTrend: document.getElementById('sstat-tasks-trend'),
        productivityTrend: document.getElementById('sstat-prod-trend'),
        fixesTrend: document.getElementById('sstat-fixes-trend'),

        chartTitle: document.getElementById('chart-title'),
        chart: document.getElementById('summary-chart'),

        teamBody: document.getElementById('summary-breakdown-body')
    };

    function escapeHTML(value) {
        return String(value ?? '').replace(/[&<>"']/g, function (char) {
            return {
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#039;'
            }[char];
        });
    }

    // ------------------------------------------
    // FORMAT KPI TREND
    // ------------------------------------------

    function setTrend(element, value, type) {

        element.className = 'trend';

        if (value === null || value === undefined) {
            element.textContent = '— No previous data';
            return;
        }

        const number = Number(value);

        let arrow = '→';
        let label = '';

        if (type === 'absolute') {

            if (number > 0) {
                arrow = '↑';
            } else if (number < 0) {
                arrow = '↓';
            }

            label = `${Math.abs(number)} vs last period`;

        } else {

            if (number > 0) {
                arrow = '↑';
            } else if (number < 0) {
                arrow = '↓';
            }

            if (type === 'points') {
                label = `${Math.abs(number).toFixed(1)} percentage points vs last period`;
            } else {
                label = `${Math.abs(number).toFixed(1)}% vs last period`;
            }
        }

        if (number > 0) {
            element.classList.add('up');
        } else if (number < 0) {
            element.classList.add('down');
        }

        element.textContent = `${arrow} ${label}`;
    }

    // ------------------------------------------
    // UPDATE KPI CARDS
    // ------------------------------------------

    function renderKPIs(kpis, trends) {

        el.hours.textContent =
            `${Number(kpis.hours_logged || 0).toFixed(1)}h`;

        el.tasks.textContent =
            Number(kpis.tasks_completed || 0);

        el.productivity.textContent =
            `${Number(kpis.avg_productivity || 0).toFixed(1)}%`;

        el.fixes.textContent =
            Number(kpis.instant_fixes_closed || 0);

        setTrend(el.hoursTrend, trends.hours, 'percent');

        setTrend(el.tasksTrend, trends.tasks, 'percent');

        setTrend(el.productivityTrend, trends.productivity, 'points');

        setTrend(el.fixesTrend, trends.instant_fixes, 'absolute');
    }

    // ------------------------------------------
    // RENDER CHART
    // ------------------------------------------

    function renderChart(chartData, title) {

        el.chartTitle.textContent = title || 'Tasks completed';

        if (!chartData || chartData.length === 0) {
            el.chart.innerHTML = `
                <div class="text-center">No chart data available.</div>
            `;
            return;
        }

        const maxValue = Math.max(
            ...chartData.map(item => Number(item.value || 0)),
            1
        );

        const maxBarHeight = 110;

        let html = '';

        chartData.forEach(function (item) {

            const value = Number(item.value || 0);

            const barHeight = value > 0
                ? Math.max(4, (value / maxValue) * maxBarHeight)
                : 0;

            html += `
                <div class="sc-col"
                     title="${escapeHTML(item.label)}: ${value} tasks">

                    <div class="sc-bar"
                         style="height:${barHeight}px;"
                         data-value="${value}">
                    </div>

                    <span class="sc-lbl">
                        ${escapeHTML(item.label)}
                    </span>

                </div>
            `;
        });

        el.chart.innerHTML = html;
    }

    // ------------------------------------------
    // RENDER TEAM BREAKDOWN
    // ------------------------------------------

    function renderTeam(team) {

        if (!team || team.length === 0) {

            el.teamBody.innerHTML = `
                <tr>
                    <td colspan="5" class="text-center">
                        No team data available.
                    </td>
                </tr>
            `;

            return;
        }

        let html = '';

        team.forEach(function (member) {

            const productivity = Number(member.productivity || 0);

            let productivityClass = 'low';

            if (productivity >= 80) {
                productivityClass = 'high';
            } else if (productivity >= 60) {
                productivityClass = 'mid';
            }

            let trendText = '→ Steady';
            let trendStyle = 'color:var(--ink-400);';

            if (member.trend === 'improving') {
                trendText = '↑ Improving';
                trendStyle = 'color:var(--success-600);';
            } else if (member.trend === 'declining') {
                trendText = '↓ Declining';
                trendStyle = 'color:var(--danger-600);';
            } else if (member.trend === 'new') {
                trendText = '— New';
            }

            html += `
                <tr>

                    <td>${escapeHTML(member.name)}</td>

                    <td>${escapeHTML(member.hours)}</td>

                    <td>${Number(member.tasks_completed || 0)}</td>

                    <td>
                        <span class="prod-pill ${productivityClass}">
                            ${productivity.toFixed(1)}%
                        </span>
                    </td>

                    <td style="${trendStyle} font-weight:700;">
                        ${trendText}
                    </td>

                </tr>
            `;
        });

        el.teamBody.innerHTML = html;
    }

    // ------------------------------------------
    // LOAD SUMMARY API
    // ------------------------------------------

    async function loadSummary(period) {

        if (summaryLoading) return;

        currentPeriod = period || currentPeriod;

        summaryLoading = true;

        el.chart.innerHTML = `
            <div class="text-center">Loading chart...</div>
        `;

        el.teamBody.innerHTML = `
            <tr>
                <td colspan="5" class="text-center">
                    Loading summary...
                </td>
            </tr>
        `;

        try {

            const params = new URLSearchParams({
                period: currentPeriod
            });

            const response = await fetch(
                `${API_URL}?${params.toString()}`,
                {
                    method: 'GET',
                    credentials: 'same-origin',
                    headers: {
                        'Accept': 'application/json'
                    }
                }
            );

            const data = await response.json();

            if (!response.ok || !data.status) {
                throw new Error(
                    data.message || 'Unable to load summary.'
                );
            }

            renderKPIs(
                data.kpis || {},
                data.trends || {}
            );

            renderChart(
                data.chart || [],
                data.chart_title
            );

            renderTeam(data.team || []);

        } catch (error) {

            console.error('Summary API Error:', error);

            el.chart.innerHTML = `
                <div class="text-center">
                    ${escapeHTML(error.message)}
                </div>
            `;

            el.teamBody.innerHTML = `
                <tr>
                    <td colspan="5" class="text-center">
                        ${escapeHTML(error.message)}
                    </td>
                </tr>
            `;

        } finally {

            summaryLoading = false;
        }
    }

    // ------------------------------------------
    // PERIOD TAB SWITCHING
    // ------------------------------------------

    window.showPeriod = function (button, period) {

        document.querySelectorAll(
            '#view-summary .ptab'
        ).forEach(function (tab) {
            tab.classList.remove('active');
        });

        if (button) {
            button.classList.add('active');
        }

        loadSummary(period);
    };

    // ------------------------------------------
    // PAGE INITIALIZATION
    // ------------------------------------------

    window.loadSummary = loadSummary;

    // Load the default daily summary.
    loadSummary('daily');

})();



(function () {
    const API_URL = '/taskmanager/api/weekly-meetings/';
    const DETAIL_URL = '/taskmanager/api/weekly-meetings/';

    let currentTab = 'upcoming';
    let selectedMeetingId = null;
    let searchTimer = null;

         // Expose selected meeting ID to the Add Topic modal
    window.getSelectedWeeklyMeetingId = function () {
        return selectedMeetingId;
    };

    // Expose a function to refresh the selected meeting details
    window.refreshSelectedWeeklyMeeting = function () {
        if (selectedMeetingId) {
            selectMeeting(selectedMeetingId);
        }
    };

    const listUpcoming = document.getElementById('qtab-upcoming');
    const listCompleted = document.getElementById('qtab-completed');
    const detailWrap = document.getElementById('meeting-detail-wrap');
    const searchInput = document.getElementById('meeting-search');
    const hostFilter = document.getElementById('meeting-host-filter');

    function esc(value) {
        return String(value ?? '').replace(/[&<>"']/g, char => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            '"': '&quot;',
            "'": '&#39;'
        })[char]);
    }

    function avatar(user) {
        if (user && user.image) {
            return `
                <img
                    src="${esc(user.image)}"
                    alt="${esc(user.name)}"
                    class="meeting-avatar-img"
                    onerror="this.style.display='none'"
                >
            `;
        }

        return `<div class="a">${esc(user?.initials || 'U')}</div>`;
    }

    function formatDuration(seconds) {
        if (seconds === null || seconds === undefined) {
            return 'Not yet started';
        }

        const value = Number(seconds);
        const h = Math.floor(value / 3600);
        const m = Math.floor((value % 3600) / 60);
        const s = value % 60;

        return [h, m, s]
            .map(v => String(v).padStart(2, '0'))
            .join(':');
    }

    async function fetchJSON(url) {
        const response = await fetch(url, {
            credentials: 'same-origin',
            headers: { 'Accept': 'application/json' }
        });

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Request failed');
        }

        return data;
    }


    function renderMeetingList(meetings, container) {
        if (!meetings.length) {
            container.innerHTML =
                '<div class="meeting-loading">No meetings found.</div>';
            return;
        }

        container.innerHTML = meetings.map(meeting => {
            const members = meeting.invited_members || [];
            const visibleMembers = members.slice(0, 4);

            const avatars = visibleMembers.map(user =>
                avatar(user)
            ).join('');

            const extra = members.length > 4
                ? `<div class="a">+${members.length - 4}</div>`
                : '';

            const progress = meeting.progress || 0;

            const badge = meeting.is_completed
                ? `<div class="m-progress-row">
                    <div class="m-progress-track">
                        <div class="m-progress-fill"
                             style="width:${progress}%"></div>
                    </div>
                    <div class="m-progress-txt">
                        ${meeting.completed_topics}/${meeting.total_topics} done
                    </div>
                   </div>`
                : `<span class="m-upcoming-badge">
                    📅 ${esc(meeting.start_date || 'Scheduled')}
                   </span>`;

            return `
                <div class="meeting-row ${selectedMeetingId === meeting.id ? 'selected' : ''}"
                     data-meeting-id="${meeting.id}">
                    <div class="m-idbox">${meeting.id}</div>
                    <div class="m-main">
                        <div class="m-title">${esc(meeting.title)}</div>
                        <div class="m-meta">
                            Host: ${esc(meeting.host.name)}
                            · ${esc(meeting.start_date || '')},
                            ${esc(meeting.start_time || '')}
                        </div>
                        <div class="m-avatars">${avatars}${extra}</div>
                        ${badge}
                    </div>
                </div>`;
        }).join('');
    }

    async function loadMeetings() {
        const params = new URLSearchParams({
                status: currentTab,
            });

            if(searchInput.value){
                params.set('search', searchInput.value.trim()); 
            }

            if (hostFilter.value) {
                params.set('host_id', hostFilter.value);
            }

        const container = currentTab === 'upcoming'
            ? listUpcoming
            : listCompleted;

        container.innerHTML =
            '<div class="meeting-loading">Loading meetings...</div>';

        try {
            const data = await fetchJSON(`${API_URL}?${params}`);

            renderHosts(data.hosts || []);
            renderMeetingList(data.meetings || [], container);

            if (data.meetings.length) {
                const selectedExists = data.meetings.some(
                    m => m.id === selectedMeetingId
                );

                if (!selectedExists) {
                    await selectMeeting(data.meetings[0].id);
                }
            } else if (currentTab === 'upcoming' || currentTab === 'completed') {
                if (selectedMeetingId !== null) {
                    selectedMeetingId = null;
                    detailWrap.innerHTML =
                        '<div class="meeting-loading">Select a meeting to view details.</div>';
                }
            }

        } catch (error) {
            console.error('Meeting list error:', error);
            container.innerHTML =
                '<div class="meeting-loading">Unable to load meetings.</div>';
        }
    }

    async function selectMeeting(id) {
        selectedMeetingId = Number(id);

        document.querySelectorAll('.meeting-row').forEach(row => {
            row.classList.toggle(
                'selected',
                Number(row.dataset.meetingId) === selectedMeetingId
            );
        });

        detailWrap.innerHTML =
            '<div class="meeting-loading">Loading meeting details...</div>';

        try {
            const data = await fetchJSON(`${DETAIL_URL}${id}/`);
            renderMeetingDetail(data.meeting);
        } catch (error) {
            console.error('Meeting detail error:', error);
            detailWrap.innerHTML =
                '<div class="meeting-loading">Unable to load meeting details.</div>';
        }
    }

    function renderMeetingDetail(meeting) {
        const host = meeting.host;
        const members = meeting.invited_members || [];
        const topics = meeting.topics || [];

        const invitedHTML = members.map(user =>
            avatar(user)
        ).join('');

        const topicsHTML = topics.length
            ? topics.map(topic => {
                const assigned = topic.assigned_members || [];

                const assignedHTML = assigned.map(user => `
                    <div class="assigned-chip">
                        ${avatar(user)}
                        <span>${esc(user.name)}</span>
                    </div>
                `).join('');

                return `
                    <div class="topic-card">
                        <div class="topic-top">
                            <div class="topic-check ${topic.is_completed ? 'checked' : ''}"
                                 data-topic-id="${topic.id}"
                                 role="button"
                                 aria-label="Toggle topic completion">
                                ${topic.is_completed ? '✓' : ''}
                            </div>
                            <div class="topic-title">${esc(topic.topic)}</div>
                        </div>

                        <p class="topic-action">
                            ${esc(topic.action || 'No additional notes for this topic.')}
                        </p>

                        <div class="topic-foot">
                            <div class="topic-foot-left">
                                ${assignedHTML}
                                <div class="files-chip">📎 ${topic.files_count || 0} files</div>
                                <span>Created ${esc(topic.created || '')}</span>
                            </div>
                            <button class="notify-btn"
                                    data-topic-notify="${topic.id}">
                                🔔 Notify
                            </button>
                        </div>
                    </div>`;
            }).join('')
            : `<p style="font-size:12px;color:var(--ink-400);text-align:center;padding:30px 0;">
                No topics added yet.
               </p>`;

        detailWrap.innerHTML = `
            <div class="meeting-detail active">
                <div class="detail-head">
                    <div class="dh-left">
                        <div class="dh-id">${meeting.id}</div>
                        <div class="dh-title">
                            <h1>${esc(meeting.title)}</h1>
                            <span>
                                Hosted by ${esc(host.name)}
                                · ${esc(meeting.start_date || '')}
                                · ${esc(meeting.start_time || '')}
                                · Duration ${formatDuration(meeting.duration)}
                            </span>
                        </div>
                    </div>
                    <button class="share-btn" data-share-meeting="${meeting.id}">
                        📤 Share Summary
                    </button>
                </div>

                <div class="meta-strip">
                    <div class="meta-tile">
                        <div class="l">Start Date</div>
                        <div class="v">${esc(meeting.start_date || '-')}</div>
                    </div>
                    <div class="meta-tile">
                        <div class="l">Start Time</div>
                        <div class="v">${esc(meeting.start_time || '-')}</div>
                    </div>
                    <div class="meta-tile">
                        <div class="l">Duration</div>
                        <div class="v">${formatDuration(meeting.duration)}</div>
                    </div>
                    <div class="meta-tile">
                        <div class="l">Topics</div>
                        <div class="v">${topics.length}</div>
                    </div>
                </div>

                <div class="invited-row">
                    <span class="lbl">Invited:</span>
                    <div class="invited-avatars">${invitedHTML}</div>
                </div>

                <div class="topics-head">
                    <h3>Topics &amp; Action Items</h3>
                    <button onclick="openAddTopicModal()" type="button" class="add-topic-btn"
                            data-add-topic="${meeting.id}">
                        + Add Topic
                    </button>
                </div>

                ${topicsHTML}
            </div>`;
    }

    // Event delegation for meeting selection
    document.addEventListener('click', function (event) {
        const row = event.target.closest('.meeting-row[data-meeting-id]');

        if (row) {
            selectMeeting(row.dataset.meetingId);
            return;
        }

        const topicCheck = event.target.closest('.topic-check[data-topic-id]');

        if (topicCheck) {
            // Completion API will be connected in the next step.
            console.log('Topic selected:', topicCheck.dataset.topicId);
            return;
        }

        const addTopic = event.target.closest('[data-add-topic]');

        if (addTopic) {
            console.log('Add topic for meeting:', addTopic.dataset.addTopic);
            return;
        }

        const notify = event.target.closest('[data-topic-notify]');

        if (notify) {
            console.log('Notify topic:', notify.dataset.topicNotify);
            return;
        }

        const share = event.target.closest('[data-share-meeting]');

        if (share) {
            console.log('Share meeting:', share.dataset.shareMeeting);
        }
    });

    window.showQTab = function (button, tab) {
        currentTab = tab;

        document.querySelectorAll('#view-weeklymeeting .stab')
            .forEach(btn => btn.classList.remove('active'));

        button.classList.add('active');

        listUpcoming.classList.toggle('active', tab === 'upcoming');
        listCompleted.classList.toggle('active', tab === 'completed');

        selectedMeetingId = null;
        loadMeetings();
    };

    searchInput.addEventListener('input', function () {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(loadMeetings, 300);
    });

    hostFilter.addEventListener('change', loadMeetings);

    window.selectMeeting = function (rowOrId, id) {
        const meetingId = id || (
            typeof rowOrId === 'string' || typeof rowOrId === 'number'
                ? rowOrId
                : rowOrId?.dataset?.meetingId
        );

        if (meetingId) {
            return selectMeeting(meetingId);
        }
    };

    window.loadMeetings = loadMeetings;
    window.loadWeeklyMeetings = loadMeetings;

   

   
})();

function renderHosts(hosts) {

    const hostFilter = document.getElementById('meeting-host-filter');

    if (!hostFilter) {
        console.error('Meeting host dropdown not found!');
        return;
    }

    const previous = hostFilter.value;

    hostFilter.innerHTML =
        '<option value="">List created by: All Hosts</option>';

    (hosts || []).forEach(host => {

        const option = document.createElement('option');

        option.value = String(host.id);
        option.textContent = host.name;

        hostFilter.appendChild(option);
    });

    const exists = Array.from(hostFilter.options).some(
        option => option.value === previous
    );

    hostFilter.value = exists ? previous : '';
}


function getMeetingCsrfToken() {
    const cookie = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='));

    return cookie ? cookie.split('=')[1] : '';
}

async function scheduleMeeting() {

    const titleInput = document.getElementById('meeting-title');
    const dateInput = document.getElementById('meeting-date');
    const timeInput = document.getElementById('meeting-time');
    const messageEl = document.getElementById('meeting-create-message');
    const button = document.getElementById('meeting-create-btn');

    const title = titleInput.value.trim();
    const date = dateInput.value;
    const time = timeInput.value;

    const inviteState = teamSearchState.meetinginvite;
    if (!inviteState || button.disabled) return;

    // Validation
    if (!title) {
        messageEl.textContent = 'Please enter meeting title.';
        return;
    }

    if (!date) {
        messageEl.textContent = 'Please select meeting date.';
        return;
    }

    if (!time) {
        messageEl.textContent = 'Please select meeting time.';
        return;
    }

    const payload = {
        title: title,
        date: date,
        time: time,
        invited_users: inviteState.selectedIds
    };

    button.disabled = true;
    button.textContent = 'Scheduling...';
    messageEl.textContent = '';

    try {

        const response = await fetch(
            '/taskmanager/api/weekly-meetings/create/',
            {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getMeetingCsrfToken()
                },
                body: JSON.stringify(payload)
            }
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to schedule meeting.');
        }

        messageEl.textContent = 'Meeting scheduled successfully!';

        // Reset form
        titleInput.value = '';
        dateInput.value = '';
        timeInput.value = '';

        delete teamSearchState.meetinginvite;
        document.getElementById('ts-meetinginvite-chips').textContent = '';

        // Close modal
        closeSchedule();

        // Refresh meeting list
        if (typeof loadMeetings === 'function') {
            loadMeetings();
        }

    } catch (error) {

        messageEl.textContent = error.message;
        console.error('Schedule Meeting Error:', error);

    } finally {

        button.disabled = false;
        button.textContent = 'Schedule Meeting';

    }
}

async function openAddTopicModal() {

    const meetingId = window.getSelectedWeeklyMeetingId
        ? window.getSelectedWeeklyMeetingId()
        : null;

    if (!meetingId) {
        alert('Please select a meeting first.');
        return;
    }

    document.getElementById('modal-add-topic')
        .classList.add('open');

    const assignSelect =
        document.getElementById('meeting-topic-assign');

    assignSelect.innerHTML = '<option>Loading team members...</option>';

    try {

        const response = await fetch(
            '/taskmanager/api/weekly-meeting-users/',
            {
                credentials: 'same-origin',
                headers: { 'Accept': 'application/json' }
            }
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(data.message || 'Unable to load team members.');
        }

        window.meetingTopicUsers = data.users;

        initTeamSearch(
            'meetingtopicassign',
            'multi',
            data.users
        );

        

    } catch (error) {
        assignSelect.innerHTML = '';
        document.getElementById('meeting-topic-message').textContent =
            error.message;
    }
}


function renderMeetingAssignUsers(users) {

    const container = document.getElementById('meeting-assign-options');
    const select = document.getElementById('meeting-topic-assign');

    if (!container || !select) return;

    container.innerHTML = '';
    select.innerHTML = '';

    if (!Array.isArray(users) || users.length === 0) {
        container.innerHTML = `
            <p class="assign-empty">No team members found.</p>
        `;
        updateMeetingAssignLabel();
        return;
    }

    users.forEach(user => {

        // Hidden select option for existing saveMeetingTopic()
        const option = document.createElement('option');
        option.value = user.id;
        option.textContent = user.name;

        select.appendChild(option);

        // Checkbox option
        const label = document.createElement('label');
        label.className = 'assign-option';

        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.value = user.id;

        checkbox.addEventListener('change', function () {

            option.selected = this.checked;

            updateMeetingAssignLabel();
        });

        const name = document.createElement('span');
        name.textContent = user.name;

        label.appendChild(checkbox);
        label.appendChild(name);

        container.appendChild(label);
    });

    updateMeetingAssignLabel();
}

function updateMeetingAssignLabel() {

    const select = document.getElementById('meeting-topic-assign');
    const label = document.getElementById('meeting-assign-label');

    if (!select || !label) return;

    const selected = Array.from(select.selectedOptions);

    if (selected.length === 0) {
        label.textContent = 'Select team members';
        label.classList.remove('assign-selected');
    } else if (selected.length === 1) {
        label.textContent = selected[0].textContent;
        label.classList.add('assign-selected');
    } else {
        label.textContent = selected.length + ' members selected';
        label.classList.add('assign-selected');
    }
}

function closeAddTopicModal() {
    document.getElementById('modal-add-topic')
        .classList.remove('open');
}

function toggleMeetingAssignDropdown() {
    document.getElementById('meeting-assign-menu')
        .classList.toggle('open');
}

function filterMeetingAssignUsers() {

    const search = document.getElementById('meeting-assign-search')
        .value.toLowerCase();

    document.querySelectorAll('#meeting-assign-options .assign-option')
        .forEach(item => {
            item.style.display = item.textContent.toLowerCase()
                .includes(search) ? 'flex' : 'none';
        });
}


async function saveMeetingTopic() {

    const meetingId = window.getSelectedWeeklyMeetingId
        ? window.getSelectedWeeklyMeetingId()
        : null;

    const topicInput = document.getElementById('meeting-topic');
    const actionInput = document.getElementById('meeting-topic-action');
    const assignSelect = document.getElementById('meeting-topic-assign');
    const messageEl = document.getElementById('meeting-topic-message');
    const saveBtn = document.getElementById('meeting-topic-save-btn');

    const topic = topicInput.value.trim();
    const action = actionInput.value.trim();

    const state = teamSearchState['meetingtopicassign'];

    const assignedUsers = state
        ? state.selectedIds
        : [];


    // Validation
    if (!meetingId) {
        messageEl.textContent = 'Please select a meeting first.';
        return;
    }

    if (!topic) {
        messageEl.textContent = 'Please enter a topic.';
        topicInput.focus();
        return;
    }

    const payload = {
        meeting_id: meetingId,
        topic: topic,
        action: action,
        assigned_users: assignedUsers
    };

    saveBtn.disabled = true;
    saveBtn.textContent = 'Saving...';
  

    try {

        const response = await fetch(
            '/taskmanager/api/weekly-meeting-topics/create/',
            {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getMeetingCsrfToken()
                },
                body: JSON.stringify(payload)
            }
        );

        const data = await response.json();

        if (!response.ok || !data.status) {
            throw new Error(
                data.message || 'Unable to save meeting topic.'
            );
        }

        // Reset topic fields
        topicInput.value = '';
        actionInput.value = '';

        // Clear assigned members
        Array.from(assignSelect.options).forEach(option => {
            option.selected = false;
        });

        document.querySelectorAll(
            '#meeting-assign-options input[type="checkbox"]'
        ).forEach(checkbox => {
            checkbox.checked = false;
        });

        updateMeetingAssignLabel();

        teamSearchState.meetingtopicassign.selected = [];
        teamSearchState.meetingtopicassign.selectedIds = [];

        renderTeamChips('meetingtopicassign');


        // Close modal
        closeAddTopicModal();

        // Refresh selected meeting details
        if (window.refreshSelectedWeeklyMeeting) {
            window.refreshSelectedWeeklyMeeting();
        }

        console.log('Meeting topic created:', data.topic);

    } catch (error) {

        messageEl.textContent = error.message;
        console.error('Save Meeting Topic Error:', error);

    } finally {

        saveBtn.disabled = false;
        saveBtn.textContent = 'Save Topic';

    }
}




function formatLeaveDays(value) {
    return Number(value || 0).toString();
}

function formatDate(dateString) {
    if (!dateString) return '-';

    const parts = String(dateString)
        .substring(0, 10)
        .split('-');

    return parts.length === 3
        ? `${parts[2]}/${parts[1]}/${parts[0]}`
        : '-';
}

function escapeTimeOffHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    })[char]);
}

// =====================================
// CSRF TOKEN
// =====================================

function getTimeOffCSRFToken() {
    const input = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );

    if (input && input.value) return input.value;

    const cookie = document.cookie
        .split('; ')
        .find(row => row.startsWith('csrftoken='));

    return cookie
        ? decodeURIComponent(
            cookie.substring('csrftoken='.length)
        )
        : '';
}

// =====================================
// APPROVAL DATE FORMAT
// =====================================

function formatApprovalDate(leave) {
    if (leave.leave_type === 'multi') {
        const from = formatDate(leave.from_date);
        const to = formatDate(leave.to_date);

        return from === to ? from : `${from} – ${to}`;
    }

    return formatDate(leave.date);
}

// =====================================
// RENDER PENDING APPROVALS
// =====================================

function renderPendingApprovals(data) {
    const card = document.getElementById(
        'timeoff-approvals-card'
    );

    const container = document.getElementById(
        'timeoff-pending-approvals'
    );

    if (!card || !container) return;

    if (!data.is_super_admin) {
        card.style.display = 'none';
        container.replaceChildren();
        return;
    }

    card.style.display = '';

    const pending = Array.isArray(data.pending_approvals)
        ? data.pending_approvals
        : [];

    if (!pending.length) {
        container.innerHTML = `
            <div class="empty-approvals">
                All caught up — no pending requests.
            </div>
        `;
        return;
    }

    container.innerHTML = pending.map(leave => {
        const name = String(leave.name || 'Employee');

        const initials = name.trim()
            .split(/\s+/)
            .slice(0, 2)
            .map(part => part.charAt(0))
            .join('')
            .toUpperCase();

        const category = String(
            leave.category || 'Leave'
        ).replace(/\b\w/g, c => c.toUpperCase());

        const details = `${category} · ` +
            `${formatApprovalDate(leave)} · ` +
            `${formatLeaveDays(leave.total_days)} day(s)`;

        const id = Number(leave.id);

        if (!Number.isSafeInteger(id) || id < 1) {
            return '';
        }

        return `
            <div class="approval-row"
                 data-leave-id="${id}">

                <div class="appr-avatar">
                    ${escapeTimeOffHTML(initials)}
                </div>

                <div class="appr-main">
                    <b>${escapeTimeOffHTML(name)}</b>
                    <span>${escapeTimeOffHTML(details)}</span>
                </div>

                <div class="appr-actions">
                    <button type="button"
                            class="appr-btn approve"
                            data-decision="approved">
                        Approve
                    </button>

                    <button type="button"
                            class="appr-btn decline"
                            data-decision="declined">
                        Decline
                    </button>
                </div>
            </div>
        `;
    }).join('');
}

// =====================================
// APPROVE / DECLINE REQUEST
// =====================================

async function decideTimeOffLeave(leaveId, decision, row) {
    if (!Number.isSafeInteger(leaveId) || leaveId < 1) {
        return;
    }

    if (!['approved', 'declined'].includes(decision)) {
        return;
    }

    if (row.dataset.processing === '1') {
        return;
    }

    const action = decision === 'approved'
        ? 'approve'
        : 'decline';

    if (!window.confirm(
        `Are you sure you want to ${action} this leave request?`
    )) {
        return;
    }

    const buttons = row.querySelectorAll('button');

    row.dataset.processing = '1';

    buttons.forEach(button => {
        button.disabled = true;
    });

    try {
        const csrf = getTimeOffCSRFToken();

        const response = await fetch(
            `/timeoff/api/leave/${leaveId}/decision/`,
            {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json',
                    'Content-Type':
                        'application/x-www-form-urlencoded;charset=UTF-8',
                    'X-CSRFToken': csrf
                },
                body: new URLSearchParams({ decision })
            }
        );

        const result = await response.json();

        if (!response.ok || !result.status) {
            throw new Error(
                result.message || 'Unable to update leave request.'
            );
        }

        await loadTimeOffDashboard();

    } catch (error) {
        console.error('Leave approval error:', error);

        alert(
            error.message || 'Unable to update leave request.'
        );

        row.dataset.processing = '0';

        buttons.forEach(button => {
            button.disabled = false;
        });
    }
}

// =====================================
// DYNAMIC APPROVAL BUTTON HANDLER
// =====================================

document.addEventListener('click', function (event) {
    const button = event.target.closest(
        '#timeoff-pending-approvals button[data-decision]'
    );

    if (!button) return;

    const row = button.closest('[data-leave-id]');

    if (!row) return;

    decideTimeOffLeave(
        Number(row.dataset.leaveId),
        button.dataset.decision,
        row
    );
});

// =====================================
// LOAD TIME OFF DASHBOARD
// =====================================

async function loadTimeOffDashboard() {
    const tbody = document.getElementById(
        'timeoff-team-balance-body'
    );

    if (!tbody) return;

    try {
        const response = await fetch(
            '/timeoff/api/dashboard/',
            {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json'
                }
            }
        );

        if (!response.ok) {
            throw new Error(
                'Unable to load Time Off dashboard'
            );
        }

        const data = await response.json();

        if (!data.status) {
            throw new Error(
                'Dashboard API returned an error'
            );
        }

        // =====================================
        // PERSONAL BALANCE
        // =====================================

        const personal = data.personal_balance || {};

        const personalFields = {
            'personal-employee-name':
                personal.name || 'Employee',

            'personal-remaining':
                formatLeaveDays(personal.remaining),

            'personal-entitlement':
                formatLeaveDays(personal.allowed),

            'personal-carry-forward':
                formatLeaveDays(personal.carry_forward),

            'personal-used':
                formatLeaveDays(personal.used)
        };

        Object.entries(personalFields).forEach(
            ([id, value]) => {
                const element = document.getElementById(id);

                if (element) {
                    element.textContent = value;
                }
            }
        );

        // =====================================
        // BALANCE RING
        // =====================================

        const allowed = Number(personal.allowed || 0);
        const remaining = Number(personal.remaining || 0);

        const percentage = allowed > 0
            ? Math.min(
                100,
                Math.max(0, remaining / allowed * 100)
            )
            : 0;

        const ring = document.getElementById(
            'personal-balance-ring'
        );

        if (ring) {
            ring.setAttribute(
                'stroke-dashoffset',
                314 - (314 * percentage / 100)
            );
        }

        // =====================================
        // TEAM LEAVE BALANCE
        // =====================================

        const employees = data.team_balances || [];

        tbody.innerHTML = employees.length
            ? employees.map(employee => {

                const allowed = Number(employee.allowed || 0);
                const remaining = Number(employee.remaining || 0);

                const percentage = allowed > 0
                    ? Math.min(
                        100,
                        Math.max(0, remaining / allowed * 100)
                    )
                    : 0;

                const name = escapeTimeOffHTML(
                    employee.name
                );

                const startDate = formatDate(
                    employee.start_date
                );

                const leaveYear =
                    `${formatDate(employee.leave_year_start)} – ` +
                    `${formatDate(employee.leave_year_end)}`;

                return `
                    <tr>
                        <td>
                            <div class="name-chip">
                                <div class="p-dot"
                                    style="background:var(--p-raj);">
                                </div>
                                ${name}
                            </div>
                        </td>

                        <td>${startDate}</td>
                        <td>${leaveYear}</td>

                        <td>
                            ${formatLeaveDays(employee.extra_days)}
                        </td>

                        <td>
                            ${formatLeaveDays(employee.earned_leave)}
                        </td>

                        <td>
                            ${formatLeaveDays(employee.allowed)}
                        </td>

                        <td>
                            ${formatLeaveDays(employee.used)}
                        </td>

                        <td>
                            <div class="remain-cell">
                                <div class="remain-track">
                                    <div class="remain-fill"
                                        style="width:${percentage}%;">
                                    </div>
                                </div>
                                ${formatLeaveDays(employee.remaining)}
                            </div>
                        </td>

                        <td>
                            ${formatLeaveDays(employee.carry_forward)}
                        </td>

                        <td>
                            ${formatLeaveDays(employee.sick_days)}
                        </td>

                        <td>
                            ${formatLeaveDays(employee.unpaid_days)}
                        </td>
                    </tr>
                `;
            }).join('')
            : `
                <tr>
                    <td colspan="11">
                        No employee leave balances found.
                    </td>
                </tr>
            `;

        // =====================================
        // PENDING APPROVALS
        // =====================================

        renderPendingApprovals(data);

    } catch (error) {
        console.error('Time Off Dashboard:', error);

        tbody.innerHTML = `
            <tr>
                <td colspan="11">
                    Unable to load employee leave balances.
                </td>
            </tr>
        `;

        const container = document.getElementById(
            'timeoff-pending-approvals'
        );

        if (container) {
            container.textContent =
                'Unable to load pending approvals.';
        }
    }
}


let leaveCalendarYear = new Date().getFullYear();
let leaveCalendarMonth = new Date().getMonth() + 1;
let leaveCalendarRequestId = 0;

const leaveCalendarColors = [
    '#29996c', '#895bc7', '#c84239',
    '#3478c0', '#d18a30', '#16a3a3',
    '#b35b91', '#657d39'
];

function getCalendarColor(index) {
    return leaveCalendarColors[
        index % leaveCalendarColors.length
    ];
}

function renderCalendarMonths() {
    const container = document.getElementById(
        'leave-calendar-months'
    );

    if (!container) return;

    container.replaceChildren();

    for (let month = 1; month <= 12; month++) {
        const button = document.createElement('button');

        button.type = 'button';
        button.className = 'mtab' + (
            month === leaveCalendarMonth ? ' active' : ''
        );

        button.textContent = new Date(
            2026, month - 1, 1
        ).toLocaleString('en-US', {
            month: 'long'
        });

        button.addEventListener('click', function () {
            leaveCalendarMonth = month;
            loadLeaveCalendar();
        });

        container.appendChild(button);
    }
}

async function loadLeaveCalendar() {
    const grid = document.getElementById(
        'leave-calendar-grid'
    );

    const legend = document.getElementById(
        'leave-calendar-legend'
    );

    if (!grid || !legend) return;

    const requestId = ++leaveCalendarRequestId;

    grid.textContent = 'Loading calendar...';

    try {
        const response = await fetch(
            `/timeoff/api/calendar/?year=${leaveCalendarYear}` +
            `&month=${leaveCalendarMonth}`,
            {
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json'
                }
            }
        );

        if (!response.ok) {
            throw new Error('Unable to load calendar');
        }

        const data = await response.json();

        if (!data.status) {
            throw new Error(
                data.message || 'Calendar API error'
            );
        }

        // Ignore older responses after month switching
        if (requestId !== leaveCalendarRequestId) return;

        renderCalendarMonths();

        const employees = data.employees || [];
        const events = data.events || [];

        const colorMap = {};

        legend.replaceChildren();

        employees.forEach((employee, index) => {
            const color = getCalendarColor(index);

            colorMap[employee.user_id] = color;

            // Display employees who have events this month
            const hasEvents = events.some(
                event => event.user_id === employee.user_id
            );

            if (!hasEvents) return;

            const item = document.createElement('div');
            item.className = 'legend-item';

            const dot = document.createElement('span');
            dot.style.cssText =
                'display:inline-block;width:9px;height:9px;' +
                'border-radius:50%;margin-right:6px;';
            dot.style.background = color;

            item.appendChild(dot);
            item.appendChild(
                document.createTextNode(employee.name)
            );

            legend.appendChild(item);
        });

        const eventsByDate = {};

        events.forEach(event => {
            if (!eventsByDate[event.date]) {
                eventsByDate[event.date] = [];
            }

            eventsByDate[event.date].push(event);
        });

        grid.replaceChildren();

        const days = [
            'Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'
        ];

        days.forEach(day => {
            const el = document.createElement('div');
            el.className = 'cal-dow';
            el.textContent = day;
            grid.appendChild(el);
        });

        const firstDay = new Date(
            leaveCalendarYear,
            leaveCalendarMonth - 1,
            1
        ).getDay();

        const totalDays = new Date(
            leaveCalendarYear,
            leaveCalendarMonth,
            0
        ).getDate();

        for (let i = 0; i < firstDay; i++) {
            const empty = document.createElement('div');
            empty.className = 'cal-day empty';
            grid.appendChild(empty);
        }

        for (let day = 1; day <= totalDays; day++) {
            const dateKey =
                `${leaveCalendarYear}-` +
                `${String(leaveCalendarMonth).padStart(2, '0')}-` +
                `${String(day).padStart(2, '0')}`;

            const cell = document.createElement('div');
            cell.className = 'cal-day';

            const number = document.createElement('div');
            number.className = 'dnum';
            number.textContent = day;

            cell.appendChild(number);

            (eventsByDate[dateKey] || []).forEach(event => {
                const block = document.createElement('div');
                block.className = 'cal-leave-block';

                block.style.background =
                    colorMap[event.user_id] || '#29996c';

                const shortName = (
                    event.name || 'Employee'
                ).split(' ')[0];

                let duration = 'Full';

                if (event.day_mode === 'half') {
                    duration = event.session === 'morning'
                        ? 'Morning'
                        : event.session === 'afternoon'
                            ? 'Afternoon'
                            : 'Half';
                }

                const category =
                    event.category === 'paid' ? 'Paid' :
                    event.category === 'sick' ? 'Sick' :
                    event.category === 'unpaid' ? 'Unpaid' :
                    event.category;

                block.textContent =
                    `${shortName} (${duration}) ${category}`;

                block.title =
                    `${event.name} - ${duration} ${category}`;

                cell.appendChild(block);
            });

            grid.appendChild(cell);
        }

    } catch (error) {
        if (requestId !== leaveCalendarRequestId) return;

        console.error('Leave Calendar:', error);
        grid.textContent = 'Unable to load leave calendar.';
        legend.replaceChildren();
    }
}



// ==========================================
// ACCOUNTS DASHBOARD STATE
// ==========================================

const accountsState = {
    filter: 'active',
    page: 1,
    perPage: 20,
    search: '',
    totalPages: 1,
    requestId: 0,
    controller: null
};

// ==========================================
// HELPERS
// ==========================================

function escapeAccountHTML(value) {
    return String(value ?? '').replace(/[&<>"']/g, char => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#039;'
    })[char]);
}

function formatAccountMoney(value) {
    if (value === null || value === undefined || value === '') {
        return '—';
    }

    const number = Number(value);

    if (!Number.isFinite(number)) return '—';

    return '$' + number.toLocaleString('en-US', {
        minimumFractionDigits: 0,
        maximumFractionDigits: 2
    });
}

function setAccountText(id, value) {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
}

// ==========================================
// RENDER SUMMARY CARDS
// ==========================================

function renderAccountsSummary(summary) {
    setAccountText(
        'acc-stat-active',
        summary.active_accounts ?? 0
    );

    setAccountText(
        'acc-stat-online',
        summary.online_accounts ?? 0
    );

    setAccountText(
        'acc-stat-deactivated',
        summary.deactivated_accounts ?? 0
    );

    setAccountText(
        'acc-stat-income',
        formatAccountMoney(summary.total_annual_income)
    );
}

// ==========================================
// RENDER ACCOUNT TABLE
// ==========================================

function renderAccountsTable(accounts) {
    const tbody = document.getElementById(
        'acc-list-tbody'
    );

    if (!tbody) return;

    if (!accounts.length) {
        tbody.innerHTML = `
            <tr>
                <td colspan="12" style="text-align:center;padding:25px;">
                    No accounts found.
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = accounts.map(account => {
        const id = Number(account.id);

        if (!Number.isSafeInteger(id) || id < 1) {
            return '';
        }

        const ref = escapeAccountHTML(account.ref);
        const company = escapeAccountHTML(
            account.company || '—'
        );

        const owner = escapeAccountHTML(
            account.owner || '—'
        );

        const region = escapeAccountHTML(
            account.region || '—'
        );

        const phone = escapeAccountHTML(
            account.phone || '—'
        );

        return `
            <tr>
                <td>${ref}</td>

                <td>
                    <b>${company}</b>
                </td>

                <td>${owner}</td>
                <td>${region}</td>

                <td>${Number(account.brands || 0)}</td>
                <td>${Number(account.locations || 0)}</td>

                <td>
                    ${formatAccountMoney(account.annual_income)}
                </td>

                <td>
                    ${formatAccountMoney(account.integration)}
                </td>

                <td>
                    ${formatAccountMoney(account.extras)}
                </td>

                <td>
                    <b>${formatAccountMoney(account.total)}</b>
                </td>

                <td>${phone}</td>

                <td>
                    <div class="row-actions">

                        <button type="button"
                                class="ra-mini"
                                data-account-action="view"
                                data-account-id="${id}"
                                title="View Account">
                            👁
                        </button>

                        <button type="button"
                                class="ra-mini"
                                data-account-action="edit"
                                data-account-id="${id}"
                                title="Edit Account">
                            ✎
                        </button>

                    </div>
                </td>
            </tr>
        `;
    }).join('');
}

// ==========================================
// RENDER PAGINATION
// ==========================================

function renderAccountsPagination(pagination) {
    const page = Number(pagination.page || 1);
    const perPage = Number(pagination.per_page || 20);
    const total = Number(pagination.total_records || 0);
    const totalPages = Number(pagination.total_pages || 1);

    accountsState.totalPages = totalPages;

    const start = total
        ? (page - 1) * perPage + 1
        : 0;

    const end = Math.min(page * perPage, total);

    setAccountText(
        'acc-list-count',
        `Showing ${start} to ${end} of ${total} entries`
    );

    setAccountText(
        'acc-page-info',
        `Page ${page} of ${totalPages}`
    );

    const previous = document.getElementById(
        'acc-prev-page'
    );

    const next = document.getElementById(
        'acc-next-page'
    );

    if (previous) {
        previous.disabled = !pagination.has_previous;
    }

    if (next) {
        next.disabled = !pagination.has_next;
    }
}

// ==========================================
// LOAD ACCOUNTS FROM DJANGO
// ==========================================

async function loadAccountsDashboard() {
    const tbody = document.getElementById(
        'acc-list-tbody'
    );

    if (!tbody) return;

    if (accountsState.controller) {
        accountsState.controller.abort();
    }

    const controller = new AbortController();
    accountsState.controller = controller;

    const requestId = ++accountsState.requestId;

    tbody.innerHTML = `
        <tr>
            <td colspan="12" style="text-align:center;padding:25px;">
                Loading accounts...
            </td>
        </tr>
    `;

    const params = new URLSearchParams({
        filter: accountsState.filter,
        page: accountsState.page,
        per_page: accountsState.perPage,
        search: accountsState.search
    });

    try {
        const response = await fetch(
            '/accounts/dashboard/?' + params.toString(),
            {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'Accept': 'application/json'
                },
                signal: controller.signal
            }
        );

        if (!response.ok) {
            throw new Error(
                `Unable to load accounts (HTTP ${response.status})`
            );
        }

        const data = await response.json();

        if (!data.status) {
            throw new Error(
                data.message || 'Accounts API error'
            );
        }

        if (requestId !== accountsState.requestId) {
            return;
        }

        renderAccountsSummary(data.summary || {});

        renderAccountsTable(data.accounts || []);

        renderAccountsPagination(data.pagination || {});

    } catch (error) {
        if (error.name === 'AbortError') return;

        if (requestId !== accountsState.requestId) {
            return;
        }

        console.error('Accounts Dashboard:', error);

        tbody.innerHTML = `
            <tr>
                <td colspan="12" style="text-align:center;padding:25px;">
                    Unable to load accounts.
                </td>
            </tr>
        `;
    } finally {
        if (accountsState.controller === controller) {
            accountsState.controller = null;
        }
    }
}

// ==========================================
// INITIALIZE ACCOUNT CONTROLS
// ==========================================

function initializeAccountsDashboard() {
    const tabs = document.getElementById(
        'account-status-tabs'
    );

    if (!tabs || tabs.dataset.initialized === '1') {
        return;
    }

    tabs.dataset.initialized = '1';

    tabs.addEventListener('click', function(event) {
        const button = event.target.closest(
            'button[data-filter]'
        );

        if (!button) return;

        const filter = button.dataset.filter;

        if (!['active', 'online', 'deactivated'].includes(filter)) {
            return;
        }

        accountsState.filter = filter;
        accountsState.page = 1;

        tabs.querySelectorAll('button[data-filter]')
            .forEach(item => {
                item.classList.toggle(
                    'active',
                    item === button
                );
            });

        loadAccountsDashboard();
    });

    const searchInput = document.getElementById(
        'accounts-search'
    );

    let searchTimer;

    searchInput?.addEventListener('input', function() {
        clearTimeout(searchTimer);

        searchTimer = setTimeout(() => {
            accountsState.search = this.value.trim();
            accountsState.page = 1;
            loadAccountsDashboard();
        }, 350);
    });

    document.getElementById('acc-prev-page')
        ?.addEventListener('click', function() {
            if (accountsState.page <= 1) return;

            accountsState.page--;
            loadAccountsDashboard();
        });

    document.getElementById('acc-next-page')
        ?.addEventListener('click', function() {
            if (
                accountsState.page >= accountsState.totalPages
            ) return;

            accountsState.page++;
            loadAccountsDashboard();
        });

    document.getElementById('acc-list-tbody')
        ?.addEventListener('click', function(event) {
            const button = event.target.closest(
                'button[data-account-action]'
            );

            if (!button) return;

            const accountId = Number(
                button.dataset.accountId
            );

            if (!Number.isSafeInteger(accountId)) return;

            if (button.dataset.accountAction === 'view') {
                viewAccountDetails(accountId);
            }

            if (button.dataset.accountAction === 'edit') {
                editAccountDetails(accountId);
            }
        });
}

// ==========================================
// VIEW ACCOUNT DETAILS
// ==========================================

function viewAccountDetails(accountId) {
    openAccountEditor(`/accounts/${accountId}/view/`);
}


function showAccountListFromEditor() {
    const entry = document.querySelector(".rnav-sub-item[onclick*=\"'accountlist'\"]");
    switchView('accountlist', entry);
}


const accountEditorInitial = new WeakMap();

function accountFormValues(form) {
    const values = {};
    for (const [name, value] of new FormData(form)) {
        if (name !== 'csrfmiddlewaretoken') (values[name] ||= []).push(value);
    }
    return values;
}

function readDraftLocation(row) {
    return {
        name: row.querySelector('.ca-loc-name').value.trim(),
        active: row.dataset.status !== 'inactive',
        number_of_users: row.querySelector('.ca-location-users').value,
        timezone: row.querySelector('.ca-location-timezone').value.trim(),
        renew_date: row.querySelector('.ca-location-renewal').value,
    };
}

function collectAccountWorkspace(panel) {
    const brands = [];
    const locations = [];
    const edits = [];
    for (const block of panel.querySelectorAll('[data-account-brand-list] > .ca-brand-block')) {
        const countries = [];
        for (const country of block.querySelectorAll('.ca-country-block')) {
            const name = country.dataset.existingCountry ?? country.querySelector('.ca-country-name').value.trim();
            const newLocations = Array.from(country.querySelectorAll('.ca-loc-item[data-status]'), readDraftLocation);
            if (block.dataset.existingBrand) {
                for (const location of newLocations) {
                    locations.push({brand_id: Number(block.dataset.existingBrand), country: name, location});
                }
            } else {
                countries.push({name, locations: newLocations});
            }
        }
        if (!block.dataset.existingBrand) {
            brands.push({
                name: block.querySelector('.field-row input').value.trim(),
                active: block.querySelector('.ca-brand-status').value === 'active',
                custom_app: block.dataset.customapp === '1',
                renew_date: block.querySelector('.ca-brand-renewal').value,
                feature_ids: Array.from(block.querySelector('.ca-brand-features').selectedOptions, option => option.value),
                countries,
            });
        }
    }

    for (const form of panel.querySelectorAll('form[data-structure-editor]')) {
        const fields = accountFormValues(form);
        if (JSON.stringify(fields) === accountEditorInitial.get(form)) continue;
        const [type, id] = form.id.split('-');
        edits.push({target: 'edit_' + type, id: Number(id), fields});
    }
    return {brands, locations, edits};
}

function updateAccountDraftSummary() {
    const panel = document.getElementById('account-editor-panel');
    const count = panel?.querySelector('[data-account-structure-count]');
    const estimate = panel?.querySelector('[data-account-license-estimate]');
    if (!count || !estimate) return;

    const brands = panel.querySelectorAll('[data-account-brand-list] > .ca-brand-block');
    let locationCount = 0;
    let monthly = 0;
    for (const brand of brands) {
        const locations = Array.from(brand.querySelectorAll('.ca-loc-item'));
        locationCount += locations.length;
        const brandActive = brand.querySelector('.ca-brand-status')?.value !== 'inactive' &&
            brand.querySelector('select[name$="-active"]')?.value !== '0';
        if (!brandActive) continue;
        const activeLocations = locations.filter(row =>
            row.dataset.status !== 'inactive' && row.querySelector('select[name$="-active"]')?.value !== '0'
        );
        for (const [index, row] of activeLocations.entries()) {
            const primary = index === 0;
            const rate = primary ? CA_RATES.primary : CA_RATES.other;
            const label = row.querySelector('.ca-loc-type');
            if (label) {
                label.classList.toggle('primary', primary);
                const price = document.createElement('span');
                price.className = 'ca-price-tag';
                price.textContent = `$${rate}/mo`;
                label.replaceChildren(primary ? 'Primary ' : 'Other ', price);
            }
            monthly += rate;
        }
        const customApp = brand.dataset.customapp === '1' || brand.querySelector('select[name$="-custom_app"]')?.value === '1';
        if (customApp) monthly += CA_RATES.customApp;
    }
    count.textContent = `${brands.length} / ${locationCount}`;
    estimate.textContent = '$' + (monthly * 12 * (1 - CA_RATES.annualDiscount / 100)).toLocaleString(undefined, {maximumFractionDigits: 2});
}

let accountEditorRevision = 0;

async function openAccountEditor(url, form = null, button = null) {
    const panel = document.getElementById('account-editor-panel');
    const revision = ++accountEditorRevision;
    if (!form) {
        const entry = document.querySelector(".rnav-sub-item[onclick*=\"'accountlist'\"]");
        switchView('accounteditor', entry);
        const content = panel.querySelector('[data-account-editor-content]');
        if (content) content.remove();
    }

    let feedback = panel.querySelector('[data-account-editor-feedback]');
    if (!feedback) {
        feedback = document.createElement('p');
        feedback.setAttribute('role', 'status');
        feedback.dataset.accountEditorFeedback = '';
        panel.prepend(feedback);
    }
    feedback.textContent = form ? 'Saving changes...' : 'Loading account...';

    const body = form ? new FormData(form) : null;
    if (body && button?.name) body.set(button.name, button.value);
    if (body && form.matches('[data-account-workspace-form]')) {
        body.set('workspace', JSON.stringify(collectAccountWorkspace(panel)));
    }
    if (button) button.disabled = true;

    try {
        const response = await fetch(url, {
            method: form ? 'POST' : 'GET',
            body,
            headers: { 'X-Account-Editor': 'dashboard' },
        });
        if (revision !== accountEditorRevision) return;
        if (response.status === 204) {
            if (panel.closest('.view').classList.contains('active')) showAccountListFromEditor();
            return;
        }
        if (!response.ok) {
            const json = response.headers.get('Content-Type')?.includes('application/json');
            const result = json ? await response.json() : null;
            throw new Error(result?.error || 'Unable to open or save this account.');
        }
        const fragment = document.createElement('template');
        fragment.innerHTML = await response.text();
        if (revision !== accountEditorRevision) return;
        if (!fragment.content.querySelector('[data-account-editor-content]')) {
            throw new Error('The account editor could not load. Check that you are still signed in.');
        }
        panel.replaceChildren(fragment.content);
        for (const editor of panel.querySelectorAll('form[data-structure-editor]')) {
            accountEditorInitial.set(editor, JSON.stringify(accountFormValues(editor)));
        }
        updateAccountDraftSummary();
        if (response.redirected && ['added', 'updated'].some(key => new URL(response.url).searchParams.has(key))) {
            panel.querySelector('#account-structure')?.scrollIntoView();
        } else if (!form) {
            panel.scrollTop = 0;
        }
    } catch (error) {
        if (revision === accountEditorRevision) {
            feedback.textContent = error.message;
            feedback.scrollIntoView({block: 'nearest'});
        }
    } finally {
        if (button) button.disabled = false;
    }
}

const accountEditorPanel = document.getElementById('account-editor-panel');
accountEditorPanel?.addEventListener('click', event => {
    const control = event.target.closest('[data-account-draft-brand], [data-account-draft-country], [data-account-draft-location]');
    if (control) {
        event.preventDefault();
        if (control.hasAttribute('data-account-draft-brand')) {
            const list = accountEditorPanel.querySelector('[data-account-brand-list]');
            list.querySelector('[data-empty-brands]')?.remove();
            addBrandBlock(list).querySelector('input').focus();
        } else if (control.hasAttribute('data-account-draft-country')) {
            addCountryBlock(control);
            control.previousElementSibling.lastElementChild.querySelector('.ca-country-name').focus();
        } else {
            addLocationRow(control);
            control.previousElementSibling.lastElementChild.querySelector('.ca-loc-name').focus();
        }
        return;
    }
    const link = event.target.closest('[data-account-editor-back], [data-account-editor-open]');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (link.hasAttribute('data-account-editor-back')) {
        accountEditorRevision++;
        showAccountListFromEditor();
    } else {
        openAccountEditor(link.href);
    }
});
accountEditorPanel?.addEventListener('change', updateAccountDraftSummary);
accountEditorPanel?.addEventListener('submit', event => {
    event.preventDefault();
    if (event.target.dataset.saving) return;
    event.target.dataset.saving = 'true';
    openAccountEditor(event.target.getAttribute('action'), event.target, event.submitter)
        .finally(() => { delete event.target.dataset.saving; });
});

function editAccountDetails(accountId) {
    openAccountEditor(`/accounts/${accountId}/edit/`);
}





// Make available to HTML onclick
window.saveMeetingTopic = saveMeetingTopic;


window.filterMeetingAssignUsers = filterMeetingAssignUsers;

window.toggleMeetingAssignDropdown = toggleMeetingAssignDropdown;




document.addEventListener('DOMContentLoaded', () => {
    if (new URLSearchParams(window.location.search).get('view') === 'accountlist') {
        const entry = document.querySelector(".rnav-sub-item[onclick*=\"'accountlist'\"]");
        switchView('accountlist', entry);
    }
});