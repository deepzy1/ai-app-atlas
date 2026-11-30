'use strict';
// Business ideas stay in memory. Only unguessable draft tokens persist for this tab.
let currentOpportunity = null;
let enquiryContext = null;
let deletionReceipt = '';
let adminDeleteArmed = false;
const leadStatuses = ['new','contacted','requirements_gathered','quotation_sent','won','lost'];
const statusLabel = value => value.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
const draftTokens = {
  get() {try {const a=JSON.parse(sessionStorage.getItem('atlas-opportunities')||'[]');return Array.isArray(a)?a.filter(t=>typeof t==='string').slice(0,8):[];}catch{return [];}},
  add(token) {try {sessionStorage.setItem('atlas-opportunities',JSON.stringify([token,...this.get().filter(t=>t!==token)].slice(0,8)));}catch{}},
  remove(token) {try {sessionStorage.setItem('atlas-opportunities',JSON.stringify(this.get().filter(t=>t!==token)));}catch{}}
};
function serviceSection() {
  return `<section class="service-section"><div class="app-icon">${icon('messages-square')}</div><div><h2>Have a business idea? Let's build it together.</h2><p>Explore open-source AI foundations and turn them into a solution designed around your business.</p><small>Keep exploring yourself, or share your requirements when you're ready.</small></div><button class="secondary-button" data-contact="general">Discuss Your Project</button></section>`;
}
function selectField(name,label,values,value='',first='Choose an option',required=false) {
  return `<label>${esc(label)}<select name="${esc(name)}" ${required?'required':''}>${options(values,value,first)}</select></label>`;
}
function textField(name,label,value='',type='text',required=false,max=180) {
  return `<label>${esc(label)}<input name="${esc(name)}" type="${type}" value="${esc(value)}" ${required?'required':''} maxlength="${max}" ${type==='email'?'autocomplete="email"':''}></label>`;
}
function areaField(name,label,value='',required=false,max=3000) {
  return `<label>${esc(label)}<textarea name="${name}" rows="3" maxlength="${max}" ${required?'required minlength="15"':''}>${esc(value)}</textarea></label>`;
}
function builderPage() {
  const selected=appById(new URLSearchParams(location.search).get('app'));
  const idea=currentOpportunity?.business_idea || '';
  const prefs=currentOpportunity?.preferences || {};
  const technologies=[...new Set(state.apps.flatMap(a=>a.technologies))].sort();
  return `<section class="opportunity-hero"><div><span class="intro-topline">${icon('rocket')}FROM POSSIBILITY TO A PRACTICAL PLAN</span><h1>SaaS Opportunity Engine</h1><p>Discover AI projects. Build your business idea.</p><ol class="journey"><li>${icon('lightbulb')}Describe your idea</li><li>${icon('search')}Discover foundations</li><li>${icon('list-checks')}Explore your build plan</li></ol></div><div class="idea-orbit" aria-hidden="true">${icon('rocket')}<span>${icon('code-xml')}</span><span>${icon('chart-no-axes-combined')}</span></div></section>
  <section class="idea-panel"><div><h2>${icon('lightbulb')}Describe your SaaS idea</h2><p>What problem do you want to solve, and who is it for?</p>${selected?`<p class="editorial-note">Exploring an idea from ${esc(title(selected))}. The engine will also look for other relevant foundations.</p>`:''}<form id="idea-form"><label class="sr-only" for="business-idea">Your business idea</label><textarea id="business-idea" name="business_idea" minlength="15" maxlength="500" rows="4" required placeholder="e.g. I want to build a support assistant that answers customer questions using our product documents.">${esc(idea)}</textarea><div class="character-count"><span>No account or API key needed</span><span id="idea-count">${idea.length} / 500</span></div><div class="idea-filters">${selectField('industry','Industry',['Education','Retail & e-commerce','Professional services','Finance','Healthcare','Technology'],prefs.industry,'Any industry')}${textField('target_audience','Target audience',prefs.target_audience||'')}${selectField('difficulty','Complexity',['Beginner','Intermediate','Advanced'],prefs.difficulty,'Any complexity')}${selectField('budget_range','Budget',['Under ₹50,000','₹50,000–₹2 lakh','₹2–5 lakh','₹5 lakh+','Not sure yet'],prefs.budget_range,'Not sure yet')}${selectField('technology','Tech stack',technologies,prefs.technology,'Any technology')}</div><p class="form-error" id="idea-error" role="alert"></p><button type="submit" class="primary-button">${icon('sparkles')}Find My Matches</button><p class="draft-privacy">Keep confidential data out of your description. Drafts are retained for up to 30 days unless linked to an enquiry. <a href="/privacy" data-nav>Privacy details</a></p></form></div><aside class="idea-prompts"><strong>${icon('zap')}Try these ideas</strong>${[['AI Customer Support Bot','I want a customer support chatbot that answers product questions from company documents.'],['AI Document Analyzer','I want to analyze PDF documents and find answers across a company knowledge base.'],['AI Research Assistant','I want a research assistant that searches sources and creates research reports for consultants.'],['AI Data Analytics','I want a data analytics assistant that analyzes Excel and CSV files using natural language questions and charts.']].map(([label,value])=>`<button class="idea-prompt" data-idea="${esc(value)}">${icon('plus')}${label}</button>`).join('')}<small>Every recommendation links back to an actual catalog project.</small></aside></section>
  <section id="opportunity-results" aria-live="polite">${opportunityResults()}</section>
  <section class="content-panel opportunity-history"><h2>${icon('history')}Your opportunities</h2><p>Reopen a recent draft in this browser tab. Your project descriptions are never listed publicly.</p><div class="draft-buttons">${draftTokens.get().map((token,i)=>`<button class="secondary-button" data-draft="${esc(token)}">${icon('folder-open')}Draft ${i+1}</button>`).join('')||'<p>No drafts yet. Start with an idea above.</p>'}</div></section>${serviceSection()}`;
}
function opportunityResults() {
  if(!currentOpportunity) return `<div class="section-header">${icon('compass')}<h2>Explore possible foundations</h2><a href="/explore" data-nav class="text-link">View the library</a></div><p class="results-explainer">Describe your idea above to get recommendations with match reasons, customization needs and an MVP roadmap.</p><div class="cards">${featured().slice(0,3).map(card).join('')}</div>`;
  const matches=currentOpportunity.recommendations;
  return `<div class="section-header">${icon('star')}<h2>Your project recommendations</h2><span>${matches.length} foundations</span></div><p class="results-explainer">${esc(currentOpportunity.method||'Ranked using catalog evidence.')} These repositories are starting points; production readiness still needs review.</p>${currentOpportunity.requirements?.length?`<div class="tags requirement-tags">${currentOpportunity.requirements.map(x=>`<span class="tag">${esc(x)}</span>`).join('')}</div>`:''}${matches.length?`${roadmapSelection(matches,currentOpportunity.token)}<div class="opportunity-grid">${matches.map((match,index)=>recommendationCard(match,index)).join('')}</div>`:empty('No evidenced match found','Try a broader description or remove the complexity and technology filters. You can still discuss a custom solution.','/explore','Explore all projects')}`;
}
function recommendationCard(m,index) {
  const a=appById(m.application_id);
  return `<article class="opportunity-card"><div class="card-top"><div class="app-icon">${icon(a?appIcon(a):'bot')}</div><span class="relevance-badge">${index===0?'Top relevant foundation':'Relevant foundation'}</span></div><h3><a href="/apps/${esc(m.slug)}" data-nav>${esc(m.name)}</a></h3><p>${esc(m.synopsis)}</p><div class="tags">${m.technologies.map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</div><p class="source-evidence">${icon('circle-check')}${esc(m.match_reasons[0])}</p><details class="match-details"><summary>Explore reuse & commercial potential</summary><h4>What you could reuse</h4><ul>${m.reusable_features.map(f=>`<li>${esc(f)}</li>`).join('')}</ul><h4>Business possibility</h4><p>${esc(m.commercial_potential.offer)}</p><p><strong>For:</strong> ${esc(m.commercial_potential.audience)}</p><p>${esc(m.commercial_potential.validation)}</p><h4>Customizations to explore</h4><ul>${m.customizations.map(f=>`<li>${esc(f)}</li>`).join('')}</ul><h4>Gaps to verify</h4><ul>${m.missing_features.map(f=>`<li>${esc(f)}</li>`).join('')}</ul><a href="${esc(m.github_url)}" target="_blank" rel="noopener noreferrer" class="text-link">${icon('github')}Review original project</a></details><div class="opportunity-actions"><a class="secondary-button" href="/apps/${esc(m.slug)}" data-nav>View source guide</a><button class="secondary-button" data-plan="${m.application_id}">${icon('route')}Generate build plan</button><button class="primary-button" data-create-roadmap="${m.application_id}">${icon('list-checks')}Create interactive roadmap</button><button class="primary-button" data-contact="${m.application_id}" data-opportunity="true">${icon('message-square')}Contact Developer</button></div><div id="plan-${m.application_id}" class="build-plan"></div></article>`;
}
function roadmapMarkup(plan,id) {
  return `<h4>MVP development roadmap</h4><p class="editorial-note">${esc(plan.notice)}</p><ol>${plan.phases.map(phase=>`<li><strong>${esc(phase.title)}</strong><ul>${phase.deliverables.map(text=>`<li>${esc(text)}</li>`).join('')}</ul></li>`).join('')}</ol><div class="detail-actions"><button class="secondary-button" data-download-plan="${id}">${icon('download')}Save roadmap</button><button class="primary-button" data-contact="${id}" data-opportunity="true">Discuss this build plan</button></div>`;
}
function closeDialogButton(target) {return `<button type="button" class="icon-button" data-close-dialog="${target}" aria-label="Close dialog">${icon('x')}</button>`;}
function openEnquiry(id,useOpportunity=false) {
  const selected=appById(id);
  const opp=(useOpportunity||currentOpportunity?.recommendations.some(m=>m.application_id===selected?.id))?currentOpportunity:null;
  const match=opp?.recommendations.find(m=>m.application_id===selected?.id);
  enquiryContext={application:selected,opportunity:opp};
  const apps=opp?opp.recommendations.map(m=>appById(m.application_id)).filter(Boolean):state.apps;
  const dialog=$('#enquiry-dialog');
  dialog.innerHTML=`<div class="dialog-heading"><div><span class="eyebrow">A CONVERSATION, AT YOUR PACE</span><h2 id="enquiry-title">Discuss your project</h2></div>${closeDialogButton('enquiry-dialog')}</div><p class="dialog-intro">Tell the developer what you want to build. No account needed, and no commitment to a quotation.</p><form id="enquiry-form"><div class="form-grid">${textField('name','Your name',state.user?.name||'','text',true,80)}${textField('email','Email address',state.user?.email||'','email',true,254)}${textField('phone','Phone / WhatsApp (optional, include +country code)','','tel',false,40)}${textField('company','Company (optional)')}</div><label>Selected application<select name="application_id" id="enquiry-app"><option value="">A custom idea / not sure yet</option>${apps.map(a=>`<option value="${a.id}" ${a.id===selected?.id?'selected':''}>${esc(title(a))}</option>`).join('')}</select></label><label>Original GitHub project URL<input id="enquiry-source" type="url" readonly value="${esc(selected?.github_url||'')}" placeholder="Choose a project to include its source URL"></label>${areaField('business_idea','Your business idea',opp?.business_idea||'',true)}${areaField('required_customizations','Required customizations',match?.customizations.join('\n')||'')}${areaField('required_features','Expected features',match?.reusable_features.join('\n')||'')}<div class="form-grid">${selectField('budget_range','Budget range',['Under ₹50,000','₹50,000–₹2 lakh','₹2–5 lakh','₹5 lakh+','Not sure yet'],opp?.preferences?.budget_range||'Not sure yet','Choose budget',true)}${selectField('expected_timeline','Expected timeline',['Within a month','1–3 months','3–6 months','Flexible','Exploring'],'Exploring','Choose timeline',true)}</div>${areaField('additional_notes','Additional requirements (optional)')}<div class="honeypot" aria-hidden="true"><label>Leave this field empty<input name="website" tabindex="-1" autocomplete="off" maxlength="200"></label></div><label class="consent-label"><input type="checkbox" name="consent" required><span>I agree to be contacted about this project and understand the <a href="/privacy" target="_blank" rel="noopener">privacy notice</a>. My details are used to handle this enquiry.</span></label><p class="form-error" id="enquiry-error" role="alert"></p><button type="submit" class="primary-button">${icon('send')}Submit project enquiry</button><p class="draft-privacy">Your enquiry goes to the private developer dashboard. Save the deletion code shown after submission to remove your data later.</p></form>`;
  icons();dialog.showModal();
}
function enquiryConfirmation(data) {
  deletionReceipt=data.deletion_token;
  $('#enquiry-dialog').innerHTML=`<div class="dialog-heading"><h2 id="enquiry-title">Your enquiry is saved</h2>${closeDialogButton('enquiry-dialog')}</div><div class="confirmation-icon">${icon('circle-check')}</div><p>${esc(data.message)}</p><p>No quotation or delivery date is confirmed yet.</p><section class="deletion-receipt"><strong>Keep your private deletion code</strong><p>You can use this code on the privacy page to delete your enquiry. It will not be shown again.</p><code>${esc(data.deletion_token)}</code><button class="secondary-button" id="download-deletion">${icon('download')}Save deletion code</button></section><a href="/privacy" target="_blank" rel="noopener" class="text-link">Privacy & enquiry data</a>`;
  icons();
}
function privacyPage() {
  return pageTitle('Your idea. Your information.','Understand what we keep and choose when to remove an enquiry.','PRIVACY & ENQUIRY DATA')+`<section class="content-panel"><h2>What is stored</h2><p>Public browsing does not require an account. When you use SaaS Builder, we store your description, preferences and catalog recommendations in a private draft, accessed using an unguessable token. This tab remembers the token so you can reopen the draft. Anyone you give the token to can view that draft, so keep it private and leave sensitive data out of the description.</p><p>Unlinked opportunity drafts are removed after 30 days during the next matching request. When you create a development roadmap, a snapshot of your idea, preferences and selected projects is saved privately to your account along with milestones and task updates. Saved roadmaps remain available when their source draft expires or is removed. Deleting an enquiry does not delete an account roadmap. If you submit an enquiry, we retain the contact details and business requirements you choose to provide, your contact consent, and any linked draft so the developer can discuss, quote and deliver your project. Enquiries remain until you or the administrator delete them. Private developer notes and quotations are restricted to authorized administrators.</p><p>Optional email notifications are sent only when configured by the developer. A client confirmation, if enabled, goes to the email address you provide. Quotation and status changes are handled privately.</p><h2>Delete your enquiry</h2><p>Enter the private deletion code shown when you submitted your enquiry. This removes the enquiry and its linked draft if no other enquiry references that draft. If you lost your code, ask the developer to remove your record when they contact you.</p><form id="privacy-form"><label>Private deletion code<input name="deletion_token" minlength="40" maxlength="64" required autocomplete="off"></label><p class="form-error" id="privacy-error" role="alert"></p><button type="submit" class="secondary-button">Delete my enquiry data</button><p id="privacy-result" role="status"></p></form></section>`;
}
async function leadsPage() {
  if(!state.user) return pageTitle('Private developer dashboard','Sign in with the account granted administrator access on the server.')+empty('Administrator sign-in required','Client enquiries and notes are private.','/login','Sign in','lock-keyhole');
  if(!state.user.is_admin) return empty('Administrator access required','Your account has no access to client enquiries.','/dashboard','Your workspace','lock-keyhole');
  const p=new URLSearchParams(location.search);
  const params=new URLSearchParams({q:p.get('q')||'',status:p.get('status')||'',offset:p.get('offset')||'0'});
  if(!params.get('status'))params.delete('status');
  const [list,stats]=await Promise.all([api('/api/admin/leads?'+params),api('/api/admin/leads/stats')]);
  const count=status=>stats.counts[status]||0;
  const metrics=[['Total enquiries',stats.total],['New enquiries',count('new')],['Contacted',count('contacted')],['Requirements gathered',count('requirements_gathered')],['Quotations sent',count('quotation_sent')],['Won projects',count('won')],['Lost projects',count('lost')],['Qualified enquiries',stats.qualified]];
  const pipeline=Object.entries(stats.pipeline_by_currency).map(([currency,amount])=>`${currency} ${Number(amount).toLocaleString(undefined,{minimumFractionDigits:2})}`).join(' · ')||'No open quotes recorded';
  return pageTitle('Developer enquiries','Understand the need. Start a conversation. Build something useful.','YOUR PRIVATE DEVELOPER DASHBOARD')+`<div class="lead-metrics">${metrics.map(([label,n])=>`<div><strong>${n}</strong><span>${label}</span></div>`).join('')}</div><section class="pipeline-panel"><div><strong>${stats.conversion_rate}%</strong><span>Enquiries won</span></div><div><strong>${stats.qualification_rate}%</strong><span>Qualified enquiries</span></div><div><strong>${stats.closed_win_rate}%</strong><span>Win rate among closed enquiries</span></div><div><strong>${esc(pipeline)}</strong><span>Open quoted pipeline · grouped by currency</span></div></section><p class="editorial-note">Qualified = requirements gathered, quotation sent or won. Pipeline includes recorded quotes for open leads; it is not forecast revenue.</p><form id="lead-filter" class="lead-toolbar"><label>Search enquiries<input name="q" type="search" value="${esc(params.get('q'))}" maxlength="200" placeholder="Name, email, company or idea"></label><label>Status<select name="status">${options(leadStatuses,params.get('status'),'All statuses').replace(/>(new|contacted|requirements_gathered|quotation_sent|won|lost)</g,(_,s)=>'>'+statusLabel(s)+'<')}</select></label><button class="secondary-button" type="submit">Filter</button><a class="primary-button" href="/api/admin/leads/export?${esc(params)}">${icon('download')}Export CSV</a></form><p class="results-explainer">${list.total} matching ${list.total===1?'enquiry':'enquiries'}</p><div class="lead-table-wrap"><table class="lead-table"><thead><tr><th>Client</th><th>Project / idea</th><th>Status</th><th>Budget & timeline</th><th>Submitted</th><th>Details</th></tr></thead><tbody>${list.items.map(lead=>`<tr><td><strong>${esc(lead.name)}</strong><small>${esc(lead.email)}</small>${lead.company?`<small>${esc(lead.company)}</small>`:''}</td><td><strong>${esc(lead.project_name||'Custom project')}</strong><small>${esc(lead.business_idea.slice(0,110))}</small></td><td><span class="lead-status status-${lead.status}">${statusLabel(lead.status)}</span></td><td>${esc(lead.budget_range)}<small>${esc(lead.expected_timeline)}</small></td><td>${esc(new Date(lead.created_at).toLocaleDateString())}</td><td><button class="secondary-button" data-lead="${lead.id}">Review</button></td></tr>`).join('')||'<tr><td colspan="6">No enquiries match these filters.</td></tr>'}</tbody></table></div><div class="lead-pagination">${Number(params.get('offset'))>0?`<button class="secondary-button" data-lead-page="${Math.max(0,Number(params.get('offset'))-list.limit)}">Previous</button>`:''}${Number(params.get('offset'))+list.limit<list.total?`<button class="secondary-button" data-lead-page="${Number(params.get('offset'))+list.limit}">Next</button>`:''}</div>`;
}
async function openLead(id) {
  const lead=await api('/api/admin/leads/'+id);
  adminDeleteArmed=false;
  $('#lead-dialog').innerHTML=`<div class="dialog-heading"><div><span class="eyebrow">PRIVATE ENQUIRY #${lead.id}</span><h2 id="lead-title">${esc(lead.name)}</h2></div>${closeDialogButton('lead-dialog')}</div><p class="dialog-intro">Submitted ${esc(new Date(lead.created_at).toLocaleString())} · Contact consent recorded</p><section class="lead-source"><strong>${esc(lead.project_name||'Custom project')}</strong>${lead.project_url?`<a class="text-link" href="${esc(lead.project_url)}" target="_blank" rel="noopener noreferrer">${icon('github')}Original GitHub project</a>`:''}${lead.application_slug?`<a class="text-link" href="/apps/${esc(lead.application_slug)}" target="_blank" rel="noopener">View catalog guide</a>`:''}<div class="detail-actions"><a href="${esc(lead.email_link)}" class="secondary-button">Compose email</a>${lead.whatsapp_link?`<a href="${esc(lead.whatsapp_link)}" target="_blank" rel="noopener noreferrer" class="secondary-button">Open WhatsApp</a>`:''}</div></section><form id="lead-update-form" data-id="${lead.id}"><div class="form-grid">${textField('name','Client name',lead.name,'text',true,80)}${textField('email','Email address',lead.email,'email',true,254)}${textField('phone','Phone / WhatsApp',lead.phone,'tel',false,40)}${textField('company','Company',lead.company)}</div>${areaField('business_idea','Business idea',lead.business_idea,true)}${areaField('required_customizations','Required customizations',lead.required_customizations)}${areaField('required_features','Expected features',lead.required_features)}<div class="form-grid">${textField('budget_range','Budget range',lead.budget_range,'text',true,100)}${textField('expected_timeline','Timeline',lead.expected_timeline,'text',true,100)}</div>${areaField('additional_notes','Additional requirements',lead.additional_notes)}<div class="form-grid"><label>Lead status<select name="status" required>${leadStatuses.map(s=>`<option value="${s}" ${lead.status===s?'selected':''}>${statusLabel(s)}</option>`).join('')}</select></label><label>Quoted amount<input name="quoted_amount" type="number" min="0" max="999999999999" step="0.01" value="${esc(lead.quoted_amount??'')}"></label>${selectField('quote_currency','Quote currency',['INR','USD','EUR','GBP'],lead.quote_currency,'Choose currency',true)}</div>${areaField('private_notes','Private developer notes · administrators only',lead.private_notes,false,10000)}<p id="lead-error" class="form-error" role="alert"></p><div class="detail-actions"><button type="submit" class="primary-button">Save enquiry changes</button><button type="button" class="danger-button" data-delete-lead="${lead.id}">Delete enquiry</button></div><p class="draft-privacy">Updated ${esc(new Date(lead.updated_at).toLocaleString())}. The client cannot view private notes, quotes or this dashboard.</p></form>`;
  icons();$('#lead-dialog').showModal();
}
function downloadText(filename,text) {
  const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));
  const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
document.addEventListener('click',async event=>{
  const button=event.target.closest('button');if(!button)return;
  try {
    if(button.dataset.closeDialog) return $('#'+button.dataset.closeDialog).close();
    if(button.dataset.contact) return openEnquiry(button.dataset.contact,button.dataset.opportunity==='true');
    if(button.dataset.idea) {$('#business-idea').value=button.dataset.idea;$('#idea-count').textContent=button.dataset.idea.length+' / 500';$('#business-idea').focus();return;}
    if(button.dataset.draft) {currentOpportunity=await api('/api/opportunities/'+encodeURIComponent(button.dataset.draft));await render();return;}
    if(button.dataset.plan) {
      button.disabled=true;
      const plan=await api(`/api/opportunities/${currentOpportunity.token}/plans/${button.dataset.plan}`);
      $('#plan-'+button.dataset.plan).innerHTML=roadmapMarkup(plan,button.dataset.plan);icons();button.disabled=false;button.textContent='Refresh build plan';return;
    }
    if(button.dataset.downloadPlan) {
      const plan=await api(`/api/opportunities/${currentOpportunity.token}/plans/${button.dataset.downloadPlan}`);
      return downloadText('atlas-mvp-roadmap.txt',`${plan.project_name}\n${plan.project_url}\n\nBusiness idea: ${plan.business_idea}\n\n${plan.notice}\n\n`+plan.phases.map((phase,i)=>`${i+1}. ${phase.title}\n${phase.deliverables.map(x=>'- '+x).join('\n')}`).join('\n\n'));
    }
    if(button.id==='download-deletion') return downloadText('atlas-private-deletion-code.txt',`AI App Atlas private deletion code\n\n${deletionReceipt}\n\nKeep this private. Enter it at ${location.origin}/privacy to remove your enquiry data.\n`);
    if(button.dataset.lead) return await openLead(button.dataset.lead);
    if(button.dataset.leadPage) {const p=new URLSearchParams(location.search);p.set('offset',button.dataset.leadPage);return go('/admin/leads?'+p);}
    if(button.dataset.deleteLead) {
      if(!adminDeleteArmed){adminDeleteArmed=true;button.textContent='Confirm permanent deletion';return;}
      await api('/api/admin/leads/'+button.dataset.deleteLead,{method:'DELETE'});$('#lead-dialog').close();toast('Enquiry deleted.');return render();
    }
  }catch(error){button.disabled=false;toast(error.message);}
});
document.addEventListener('input',event=>{if(event.target.id==='business-idea')$('#idea-count').textContent=event.target.value.length+' / 500';});
document.addEventListener('change',event=>{
  if(event.target.id==='enquiry-app')$('#enquiry-source').value=appById(event.target.value)?.github_url||'';
});
document.addEventListener('submit',async event=>{
  const form=event.target;
  if(!['idea-form','enquiry-form','lead-filter','lead-update-form','privacy-form'].includes(form.id))return;
  event.preventDefault();
  const button=$('button[type=submit]',form),data=Object.fromEntries(new FormData(form));
  if(button)button.disabled=true;
  try {
    if(form.id==='idea-form') {
      $('#idea-error').textContent='';
      if(!data.budget_range)data.budget_range='Not sure yet';
      currentOpportunity=await api('/api/opportunities',{method:'POST',body:JSON.stringify(data)});
      draftTokens.add(currentOpportunity.token);await render();$('#opportunity-results').scrollIntoView({behavior:'smooth',block:'start'});
    } else if(form.id==='enquiry-form') {
      $('#enquiry-error').textContent='';
      data.application_id=data.application_id?Number(data.application_id):null;data.consent=form.elements.consent.checked;
      if(enquiryContext.opportunity)data.opportunity_token=enquiryContext.opportunity.token;
      const result=await api('/api/leads',{method:'POST',body:JSON.stringify(data)});enquiryConfirmation(result);
    } else if(form.id==='lead-filter') {
      const p=new URLSearchParams(data);for(const [k,v] of [...p])if(!v)p.delete(k);go('/admin/leads'+(p.size?'?'+p:''));
    } else if(form.id==='lead-update-form') {
      $('#lead-error').textContent='';data.quoted_amount=data.quoted_amount||null;
      await api('/api/admin/leads/'+form.dataset.id,{method:'PATCH',body:JSON.stringify(data)});
      $('#lead-dialog').close();toast('Enquiry updated.');await render();
    } else if(form.id==='privacy-form') {
      $('#privacy-error').textContent='';
      const result=await api('/api/leads/deletion',{method:'POST',body:JSON.stringify(data)});
      $('#privacy-result').textContent=result.message;form.reset();currentOpportunity=null;
      // Tokens may refer to the removed draft; forget them in this tab.
      try{sessionStorage.removeItem('atlas-opportunities');}catch{}
    }
  }catch(error){
    const id={'idea-form':'idea-error','enquiry-form':'enquiry-error','lead-update-form':'lead-error','privacy-form':'privacy-error'}[form.id];
    if(id&&$('#'+id))$('#'+id).textContent=error.message;else toast(error.message);
  }finally{if(button)button.disabled=false;}
});
