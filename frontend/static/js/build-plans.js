'use strict';
let currentRoadmap = null;
let roadmapBusy = false;
const taskStatuses = ['todo','in_progress','blocked','done'];
const taskPriorities = ['low','medium','high','critical'];
const roadmapLabel = value => value === 'todo' ? 'To do' : statusLabel(value);
function roadmapProgress(p, label='Roadmap progress') {
  return `<div class="roadmap-progress"><div><strong>${p.percent}% complete</strong><span>${p.done} of ${p.total} tasks</span></div><progress value="${p.done}" max="${p.total||1}" aria-label="${esc(label)}">${p.percent}%</progress></div>`;
}
function roadmapSelection(matches, token, chosen=[]) {
  return `<section class="roadmap-selector content-panel"><div class="section-header"><h2>${icon('route')}Build an actionable roadmap</h2><a class="text-link" href="/build-plans" data-nav>Saved roadmaps ${icon('arrow-right')}</a></div><p>Select foundations to combine into one private development plan. Edit tasks, track milestones and resume from your account.</p><div class="roadmap-choices">${matches.map(m=>`<label><input type="checkbox" data-roadmap-project value="${m.application_id}" ${chosen.includes(m.application_id)?'checked':''}><span>${esc(m.name)}</span></label>`).join('')}</div><button class="primary-button" data-generate-roadmap data-roadmap-token="${esc(token)}">${icon('sparkles')}${state.user?'Generate & save roadmap':'Sign in to create a roadmap'}</button><p class="draft-privacy">Private to your account. Effort estimates are editable planning assumptions.</p></section>`;
}
async function buildPlansPage() {
  currentRoadmap=null;
  if(!state.user) return pageTitle('Your development roadmaps','Turn an idea into milestones you can work through.')+empty('Sign in to save and track roadmaps','Your plans, task updates and history stay private to your account.','/login?next='+encodeURIComponent(location.pathname+location.search),'Sign in','route');
  const match=location.pathname.match(/^\/build-plans\/(\d+)$/);
  if(match) {
    const plan=await api('/api/build-plans/'+match[1]);
    if(location.pathname!==`/build-plans/${match[1]}`)return '';
    currentRoadmap=plan;
    return roadmapDetailMarkup(plan);
  }
  const params=new URLSearchParams(location.search);
  if(params.has('opportunity')) {
    const opp=await api('/api/opportunities/'+encodeURIComponent(params.get('opportunity')));
    const chosen=(params.get('projects')||'').split(',').map(Number);
    return pageTitle('Ready to build your roadmap','Choose the foundations for your first development milestone.')+roadmapSelection(opp.recommendations,opp.token,chosen);
  }
  const offset=Math.max(0,Number(params.get('offset'))||0);
  const history=await api('/api/build-plans?limit=12&offset='+offset);
  return pageTitle('Your development roadmaps','Pick up where you left off. Every milestone starts with one task.','YOUR PRIVATE BUILD HISTORY')+`<div class="detail-actions"><a href="/saas-builder" data-nav class="primary-button">${icon('plus')}Plan a business idea</a></div><p class="results-explainer below-fold">${history.total} saved ${history.total===1?'roadmap':'roadmaps'} · most recently updated first</p>`+(history.total?`<div class="roadmap-history">${history.items.map(p=>`<article class="roadmap-history-card"><span class="roadmap-badge">${roadmapLabel(p.progress.status)}</span><h2><a href="/build-plans/${p.id}" data-nav>${esc(p.title)}</a></h2><p>${esc(p.summary)}</p><div class="tags">${p.selected_projects.map(m=>`<span class="tag">${esc(m.name)}</span>`).join('')}</div>${roadmapProgress(p.progress)}<small>Updated ${esc(new Date(p.updated_at).toLocaleString())}</small><a href="/build-plans/${p.id}" data-nav class="text-link">Resume roadmap ${icon('arrow-right')}</a></article>`).join('')}</div><div class="lead-pagination">${offset?`<a href="/build-plans?offset=${Math.max(0,offset-12)}" data-nav class="secondary-button">Previous</a>`:''}${offset+12<history.total?`<a href="/build-plans?offset=${offset+12}" data-nav class="secondary-button">Next</a>`:''}</div>`:empty('Your first roadmap starts with an idea','Analyze a business idea, select relevant foundations and create your plan.','/saas-builder','Explore your idea','lightbulb'));
}
function roadmapDetailMarkup(plan) {
  const p=plan.progress;
  return `<div id="roadmap-detail"><nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/build-plans" data-nav>Saved roadmaps</a>${icon('chevron-right')}<span>Development plan</span></nav><section class="roadmap-overview"><span class="intro-topline">${icon('route')}YOUR IDEA, ONE MILESTONE AT A TIME</span><div class="roadmap-heading"><h1>${esc(plan.title)}</h1><button class="secondary-button" data-edit-roadmap> ${icon('pencil')}Edit overview</button></div><p>${esc(plan.summary)}</p><details class="roadmap-context"><summary>Project overview & selected foundations</summary><p>${esc(plan.business_idea)}</p><dl>${[['Audience',plan.preferences.target_audience],['Industry',plan.preferences.industry],['Stack preference',plan.preferences.technology],['Complexity',plan.preferences.difficulty],['Budget context',plan.preferences.budget_range]].filter(([,v])=>v).map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl><div class="roadmap-sources">${plan.selected_projects.map(m=>`<a href="/apps/${esc(m.slug)}" data-nav class="tag">${icon('folder-code')}${esc(m.name)}</a>`).join('')}</div></details>${roadmapProgress(p)}<div class="roadmap-stats"><div><strong>${p.estimated_hours}h</strong><span>Estimated total effort</span></div><div><strong>${p.remaining_hours}h</strong><span>Effort for unfinished tasks</span></div><div><strong>${p.blocked}</strong><span>Blocked tasks</span></div><div><strong>${plan.milestones.length}</strong><span>Milestones</span></div></div></section><p class="editorial-note">${icon('info')}${esc(plan.notice)}</p><div class="roadmap-toolbar"><label>Show tasks<select id="roadmap-status-filter"><option value="">All statuses</option>${taskStatuses.map(s=>`<option value="${s}">${roadmapLabel(s)}</option>`).join('')}</select></label><button class="secondary-button" data-reload-roadmap>${icon('refresh-cw')}Reload saved changes</button><button class="primary-button" data-contact-roadmap>Discuss this build plan</button><button class="secondary-button" data-export-roadmap>${icon('download')}Download roadmap</button><span id="roadmap-save-status" role="status">Saved · revision ${plan.revision}</span></div><div class="roadmap-layout"><nav class="milestone-nav" aria-label="Milestones">${plan.milestones.map((m,i)=>`<a href="#milestone-${m.key}"><span>${m.progress.status==='done'?icon('check'):String(i+1).padStart(2,'0')}</span><div>${esc(m.title)}<small>${m.progress.done}/${m.progress.total} done</small></div></a>`).join('')}</nav><div class="milestone-timeline">${plan.milestones.map((m,i)=>milestoneMarkup(m,i)).join('')}</div></div></div>`;
}
function milestoneMarkup(m,index) {
  return `<section class="roadmap-milestone" id="milestone-${m.key}"><div class="milestone-top"><span class="milestone-number">${String(index+1).padStart(2,'0')}</span><div><span class="eyebrow">${roadmapLabel(m.progress.status)}${m.depends_on.length?' · after '+esc(m.depends_on.join(', ')):''}</span><h2>${esc(m.title)}</h2></div><button class="icon-button" data-edit-milestone="${m.key}" aria-label="Edit ${esc(m.title)}">${icon('pencil')}</button></div><p>${esc(m.description)}</p>${roadmapProgress(m.progress,m.title+' progress')}<details class="milestone-acceptance"><summary>Acceptance criteria</summary><ul>${m.acceptance_criteria.map(c=>`<li>${esc(c)}</li>`).join('')}</ul></details><div class="roadmap-tasks">${m.tasks.map(t=>`<article class="roadmap-task ${t.status==='done'?'task-done':''}" data-task-status="${t.status}"><div class="task-top"><span class="task-priority priority-${t.priority}">${roadmapLabel(t.priority)} priority</span><span>${t.estimated_hours}h estimated</span></div><h3>${esc(t.title)}</h3><details><summary>Task details</summary><p>${esc(t.description)}</p></details><div class="task-actions"><label for="task-status-${t.id}">Status<select id="task-status-${t.id}" data-task-status-id="${t.id}" aria-label="Status for ${esc(t.title)}">${taskStatuses.map(s=>`<option value="${s}" ${t.status===s?'selected':''}>${roadmapLabel(s)}</option>`).join('')}</select></label><button class="secondary-button" data-edit-task="${t.id}">${icon('pencil')}Edit task</button></div></article>`).join('')}</div><p class="task-filter-empty" hidden>No tasks with this status in this milestone.</p></section>`;
}
function applyRoadmapFilter(value) {
  $$('.roadmap-task').forEach(el=>el.hidden=!!value&&el.dataset.taskStatus!==value);
  $$('.roadmap-milestone').forEach(el=>$('.task-filter-empty',el).hidden=!!$('.roadmap-task:not([hidden])',el));
}
function paintRoadmap(plan) {
  if(location.pathname!==`/build-plans/${plan.id}`)return;
  const filter=$('#roadmap-status-filter')?.value||'';
  const focused=document.activeElement?.id;
  currentRoadmap=plan;$('#main').innerHTML=roadmapDetailMarkup(plan);icons();
  $('#roadmap-status-filter').value=filter;applyRoadmapFilter(filter);
  if(focused)document.getElementById(focused)?.focus({preventScroll:true});
}
async function mutateRoadmap(path, changes) {
  if(roadmapBusy)throw new Error('Wait for the current save to finish.');
  roadmapBusy=true;
  const plan=currentRoadmap;
  const controls=$$('#roadmap-detail select, #roadmap-detail button');
  controls.forEach(el=>el.disabled=true);
  try {
    const result=await api('/api/build-plans/'+plan.id+path,{method:'PATCH',body:JSON.stringify({...changes,expected_revision:plan.revision})});
    paintRoadmap(result);toast('Roadmap saved.');return result;
  } finally {roadmapBusy=false;controls.forEach(el=>el.disabled=false);}
}
function openRoadmapEditor(kind,key) {
  const plan=currentRoadmap;
  const item=kind==='task'?plan.milestones.flatMap(m=>m.tasks).find(t=>t.id===Number(key)):kind==='milestone'?plan.milestones.find(m=>m.key===key):plan;
  const titleLabel=kind==='task'?'Task title':kind==='milestone'?'Milestone title':'Roadmap title';
  const description=kind==='overview'?'summary':'description';
  $('#roadmap-dialog').innerHTML=`<div class="dialog-heading"><h2 id="roadmap-editor-title">Edit ${kind}</h2>${closeDialogButton('roadmap-dialog')}</div><form id="roadmap-edit-form" data-kind="${kind}" data-key="${esc(key||'')}" data-plan-id="${plan.id}">${textField('title',titleLabel,item.title,'text',true,kind==='task'?240:180)}<label>${kind==='overview'?'Summary':'Description'}<textarea name="${description}" rows="5" required maxlength="${kind==='task'?10000:3000}">${esc(item[description])}</textarea></label>${kind==='task'?`<div class="form-grid"><label>Priority<select name="priority">${taskPriorities.map(s=>`<option value="${s}" ${s===item.priority?'selected':''}>${roadmapLabel(s)}</option>`).join('')}</select></label><label>Estimated effort (hours)<input type="number" name="estimated_hours" min="0.5" max="160" step="0.5" required value="${item.estimated_hours}"></label></div><label>Status<select name="status">${taskStatuses.map(s=>`<option value="${s}" ${s===item.status?'selected':''}>${roadmapLabel(s)}</option>`).join('')}</select></label>`:''}<p class="form-error" id="roadmap-edit-error" role="alert"></p><button type="submit" class="primary-button">Save changes</button></form>`;
  icons();$('#roadmap-dialog').showModal();
}
document.addEventListener('click',async event=>{
  const button=event.target.closest('button');if(!button)return;
  try {
    if(button.hasAttribute('data-generate-roadmap')||button.dataset.createRoadmap) {
      const ids=button.dataset.createRoadmap?[Number(button.dataset.createRoadmap)]:$$('[data-roadmap-project]:checked').map(el=>Number(el.value));
      const token=button.dataset.roadmapToken||currentOpportunity?.token;
      if(!ids.length)return toast('Select at least one foundation for your roadmap.');
      if(!state.user)return go('/login?next='+encodeURIComponent('/build-plans?opportunity='+encodeURIComponent(token)+'&projects='+ids.join(',')));
      button.disabled=true;button.textContent='Creating your roadmap…';
      const plan=await api('/api/build-plans',{method:'POST',body:JSON.stringify({opportunity_token:token,application_ids:ids})});
      go('/build-plans/'+plan.id);return;
    }
    if(button.hasAttribute('data-edit-roadmap'))return openRoadmapEditor('overview');
    if(button.dataset.editMilestone)return openRoadmapEditor('milestone',button.dataset.editMilestone);
    if(button.dataset.editTask)return openRoadmapEditor('task',button.dataset.editTask);
    if(button.hasAttribute('data-reload-roadmap')) {$('#roadmap-dialog').close();return paintRoadmap(await api('/api/build-plans/'+currentRoadmap.id));}
    if(button.hasAttribute('data-export-roadmap'))return downloadText('atlas-development-roadmap.json',JSON.stringify(currentRoadmap,null,2));
  } catch(error) {toast(error.message);}
  finally {button.disabled=false;}
});
document.addEventListener('change',async event=>{
  if(event.target.id==='roadmap-status-filter')return applyRoadmapFilter(event.target.value);
  if(!event.target.dataset.taskStatusId)return;
  const select=event.target,taskId=Number(select.dataset.taskStatusId);
  const original=currentRoadmap.milestones.flatMap(m=>m.tasks).find(t=>t.id===taskId)?.status;
  try {await mutateRoadmap('/tasks/'+taskId,{status:select.value});}
  catch(error){select.value=original;toast(error.message);}
});
document.addEventListener('submit',async event=>{
  const form=event.target;if(form.id!=='roadmap-edit-form')return;
  event.preventDefault();const button=$('button[type=submit]',form);button.disabled=true;
  try {
    if(Number(form.dataset.planId)!==currentRoadmap?.id)throw new Error('Reopen the editor on the current roadmap.');
    const data=Object.fromEntries(new FormData(form));
    if(form.dataset.kind==='task') {data.estimated_hours=Number(data.estimated_hours);await mutateRoadmap('/tasks/'+form.dataset.key,data);}
    else await mutateRoadmap('',form.dataset.kind==='milestone'?{milestone:{key:form.dataset.key,...data}}:data);
    $('#roadmap-dialog').close();
  }catch(error){$('#roadmap-edit-error').textContent=error.message;}
  finally {button.disabled=false;}
});
