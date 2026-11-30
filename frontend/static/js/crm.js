'use strict';
function crmQualificationFields(lead) {
  const q=lead.qualification;
  return `<section class="crm-review"><h3>Lead qualification</h3><p>${q.captured} of ${q.total} requirement fields captured. ${q.missing.length?'Clarify: '+q.missing.map(esc).join(', ')+'.':'All requirement fields have details.'}</p><label>Review outcome<select name="qualification_status" data-original="${lead.qualification_status}">${['needs_review','qualified','not_fit'].map(s=>`<option value="${s}" ${s===lead.qualification_status?'selected':''}>${statusLabel(s)}</option>`).join('')}</select></label>${areaField('qualification_notes','Qualification notes · decision maker, fit and next questions',lead.qualification_notes)}</section>`;
}
function crmQuoteFields(lead) {
  return `<section class="crm-review"><h3>Quotation details</h3>${selectField('quote_status','Quotation state',['draft','sent','accepted','declined'],lead.quote_status,'Choose state',true).replace('<select name="quote_status"','<select data-original="'+lead.quote_status+'" name="quote_status"')}${areaField('quote_description','Quote scope, deliverables and terms',lead.quote_description,false,5000)}<p>Mark sent only after you send the quotation. Sent and accepted require an amount. Sent/accepted/declined advances the lead to quotation sent/won/lost when its lifecycle is unchanged. Opening a compose link never marks a quote sent.</p>${lead.quote_sent_at?`<small>First recorded sent: ${esc(new Date(lead.quote_sent_at).toLocaleString())}</small>`:''}</section>`;
}
function crmExtras(lead) {
  const plan=lead.build_plan_snapshot;
  return `<div id="crm-extras" data-id="${lead.id}"><section class="crm-section"><h3>Consent record</h3><p>${lead.consent_at?'Accepted '+esc(new Date(lead.consent_at).toLocaleString()):'Legacy consent boolean retained; original acceptance time was not recorded.'} · ${esc(lead.consent_version)}</p>${lead.consent_text?`<blockquote>${esc(lead.consent_text)}</blockquote>`:''}</section>${lead.selected_projects.length?`<section class="crm-section"><h3>Submitted project context</h3><ul>${lead.selected_projects.map(m=>`<li><a class="text-link" href="/apps/${esc(m.slug)}" target="_blank" rel="noopener">${esc(m.name)}</a><small>${esc((m.technologies||[]).join(', '))}</small></li>`).join('')}</ul>${plan.title?`<details><summary>Build-plan snapshot · revision ${plan.revision}</summary><h4>${esc(plan.title)}</h4><p>${esc(plan.summary)}</p><p>${esc(plan.business_idea)}</p>${plan.milestones.map(m=>`<details><summary>${esc(m.title)}</summary><p>${esc(m.description)}</p><ul>${m.tasks.map(t=>`<li><strong>${esc(t.title)}</strong><p>${esc(t.description)}</p><small>${esc(t.priority)} · ${t.estimated_hours}h · ${esc(t.status)}</small></li>`).join('')}</ul></details>`).join('')}<p class="draft-privacy">Captured when submitted. Later account roadmap edits do not change this snapshot.</p></details>`:''}</section>`:''}<section class="crm-section"><h3>Follow-ups</h3><ul class="crm-follow-ups">${lead.follow_ups.map(f=>`<li><div><strong>${esc(f.summary)}</strong><small>${esc(new Date(f.due_at).toLocaleString())} · ${f.completed_at?'Completed':new Date(f.due_at)<new Date()?'Overdue':'Scheduled'}</small></div><button type="button" class="secondary-button" data-follow-up="${f.id}" data-lead-id="${lead.id}" data-completed="${!!f.completed_at}">${f.completed_at?'Reopen':'Mark complete'}</button></li>`).join('')||'<li>No follow-ups yet. Schedule the next conversation below.</li>'}</ul><form id="follow-up-form" class="crm-form" data-id="${lead.id}">${textField('summary','Next action','','text',true,500)}${textField('due_at','Follow-up date and time (your local timezone)','','datetime-local',true)}<button class="secondary-button" type="submit">Schedule follow-up</button><p class="form-error" role="alert"></p></form></section><section class="crm-section"><h3>Communication records</h3><p>Email and WhatsApp buttons open external clients. Delivery is not tracked. Sent/received records below are reported by the developer.</p><form id="communication-form" class="crm-form" data-id="${lead.id}"><div class="form-grid">${selectField('channel','Channel',['email','whatsapp','phone','meeting','internal'],'email','Choose channel',true)}${selectField('outcome','Record type',['note','sent','received'],'note','Choose type',true)}</div>${areaField('summary','Conversation summary (private)') }<button class="secondary-button" type="submit">Add communication record</button><p class="form-error" role="alert"></p></form></section><section class="crm-section"><h3>Activity & quotation history</h3><ol class="crm-history">${lead.activities.map(a=>`<li><div><strong>${esc(statusLabel(a.kind))}</strong><small>${esc(new Date(a.created_at).toLocaleString())} · ${esc(a.channel)} · ${a.outcome==='compose_opened'?'Compose link opened · delivery unverified':esc(a.outcome)}${a.details.source==='developer_reported'?' · developer reported':''}</small></div><p>${esc(a.summary)}</p>${a.details.before?`<details><summary>Status and quote changes</summary><dl>${Object.entries(a.details.after).filter(([k,v])=>v!==a.details.before[k]).map(([k,v])=>`<dt>${esc(statusLabel(k))}</dt><dd>${esc(a.details.before[k]??'Empty')} → ${esc(v??'Empty')}</dd>`).join('')}</dl></details>`:''}</li>`).join('')||'<li>No recorded activity for this legacy enquiry.</li>'}</ol></section></div>`;
}
async function refreshCrmExtras(id) {
  const lead=await api('/api/admin/leads/'+id);
  const target=$('#crm-extras');
  if(target?.dataset.id===String(id)) {target.outerHTML=crmExtras(lead);icons();}
}
document.addEventListener('click',async event=>{
  const link=event.target.closest('[data-compose]');
  if(link) {
    // Preserve the native external-client action. Failure to record is visible and
    // never changes status, quote state or any delivery counter.
    try {
      await api(`/api/admin/leads/${link.dataset.leadId}/communications`,{method:'POST',body:JSON.stringify({
        channel:link.dataset.compose,outcome:'compose_opened',summary:'External compose link opened; message delivery is unverified.'})});
      await refreshCrmExtras(link.dataset.leadId);
    } catch(error){toast('Compose link opened; history was not saved: '+error.message);}
  }
  const button=event.target.closest('[data-follow-up]');
  if(!button)return;
  button.disabled=true;
  try {
    await api(`/api/admin/leads/${button.dataset.leadId}/follow-ups/${button.dataset.followUp}`,{
      method:'PATCH',body:JSON.stringify({completed:button.dataset.completed!=='true'})});
    await refreshCrmExtras(button.dataset.leadId);await render();
  }catch(error){toast(error.message);}finally{button.disabled=false;}
});
document.addEventListener('submit',async event=>{
  const form=event.target;
  if(!['follow-up-form','communication-form'].includes(form.id))return;
  event.preventDefault();
  const data=Object.fromEntries(new FormData(form));
  const error=$('.form-error',form),button=$('button[type=submit]',form);
  error.textContent='';button.disabled=true;
  try {
    const follow=form.id==='follow-up-form';
    if(follow)data.due_at=new Date(data.due_at).toISOString();
    await api(`/api/admin/leads/${form.dataset.id}/${follow?'follow-ups':'communications'}`,{method:'POST',body:JSON.stringify(data)});
    await refreshCrmExtras(form.dataset.id);await render();toast(follow?'Follow-up scheduled.':'Communication record saved.');
  }catch(problem){error.textContent=problem.message;}finally{button.disabled=false;}
});
