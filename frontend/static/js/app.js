'use strict';
const $ = (selector, parent = document) => parent.querySelector(selector);
const $$ = (selector, parent = document) => [...parent.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const icon = name => `<i data-lucide="${esc(name)}" aria-hidden="true"></i>`;
const store = {get(key, fallback) {try {return JSON.parse(localStorage.getItem(key)) ?? fallback;} catch {return fallback;}}, set(key,value) {try {localStorage.setItem(key, JSON.stringify(value));} catch {}}};
const themes = {blue:'#2e7bff',purple:'#9554e3',black:'#18212f',white:'#ffffff',pink:'#df53b0',gold:'#b58a31',green:'#6baa53',teal:'#0faaa6',indigo:'#5e37d4',rose:'#d74c78',amber:'#e7a51b',slate:'#527fae'};
const compareStored = store.get('atlas-compare', []);
const state = {apps:[], categories:[], user:null, savedApps:[], saved:new Set(), progress:[], compare:Array.isArray(compareStored) ? compareStored.filter(Number.isInteger).slice(0,3) : [], limit:18, view:'grid', loading:0};
let toastTimer, searchTimer;

async function api(path, options = {}) {
  const response = await fetch(path, {credentials:'same-origin', ...options, headers:{'Content-Type':'application/json',...options.headers}});
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map(x => x.msg.replace('Value error, ', '')).join('. ') : data.detail;
    const error = new Error(detail || `Request failed (${response.status})`); error.status = response.status; throw error;
  }
  return data;
}
function icons() { if (window.lucide) lucide.createIcons(); }
function toast(message) { $('#toast').textContent=message; $('#toast').hidden=false; clearTimeout(toastTimer); toastTimer=setTimeout(() => $('#toast').hidden=true,3800); }
function go(path, replace=false) { if(replace) history.replaceState({},'',path); else history.pushState({},'',path); closeSidebar(); render(); window.scrollTo({top:0,behavior:'instant'}); }
function appById(id) {return state.apps.find(a => a.id === Number(id)) || state.savedApps.find(a => a.id === Number(id));}
function title(a) {
  const names = {'ai-data-analysis-agent':'AI Data Analyst','ai-travel-agent':'AI Travel Planner','ai-blog-to-podcast-agent':'Blog-to-Podcast','openai-research-agent':'OpenAI Research Agent','web-scraping-ai-agent':'Web Scraping Agent','mixture-of-agents':'Mixture of Agents'};
  return names[a.slug] || a.name.replace(/^(?:Project:\s*)/i,'');
}
function appIcon(a) {
  const s = a.slug;
  if (/data-analysis|data-visual|dashboard/.test(s)) return 'chart-no-axes-combined';
  if (/travel/.test(s)) return 'plane';
  if (/podcast|voice|speech|audio/.test(s)) return 'mic';
  if (/research|search/.test(s)) return 'search';
  if (/scrap|browser/.test(s)) return 'globe';
  if (/mixture|multi|team/.test(s)) return 'network';
  if (/finance|investment/.test(s)) return 'chart-candlestick';
  if (/memory|chat/.test(s)) return 'messages-square';
  return a.icon || 'bot';
}
function shortCategory(a) {
  if (/data-analysis/.test(a.slug)) return 'Analytics';
  if (/travel/.test(a.slug)) return 'Productivity';
  if (/podcast/.test(a.slug)) return 'Media';
  if (/research/.test(a.slug)) return 'Research';
  if (/scrap/.test(a.slug)) return 'Data';
  return a.category.replace(' Integrations','').replace(' & Knowledge','').replace(' Agents','').replace('Multi-Agent Teams','Agents');
}
function difficulty(a) {return `<span class="difficulty" title="${esc(a.difficulty_note)}">${icon('chart-no-axes-column-increasing')}${esc(a.difficulty)}</span>`;}
function tags(a, max=3) {return `<div class="tags">${a.technologies.slice(0,max).map(t=>`<span class="tag">${esc(t)}</span>`).join('') || '<span class="tag">See source</span>'}</div>`;}
function card(a) {return `<article class="app-card"><div class="card-top"><div class="app-icon">${icon(appIcon(a))}</div><span class="category-pill">${esc(shortCategory(a))}</span></div><h3><a href="/apps/${esc(a.slug)}" data-nav>${esc(title(a))}</a></h3><p class="synopsis">${esc(a.synopsis)}</p>${difficulty(a)}${tags(a)}<div class="card-footer"><a href="/apps/${esc(a.slug)}" data-nav>View guide ${icon('book-open')}</a><div class="card-actions"><button data-compare="${a.id}" class="${state.compare.includes(a.id)?'selected':''}" aria-label="${state.compare.includes(a.id)?'Remove':'Add'} ${esc(title(a))} ${state.compare.includes(a.id)?'from':'to'} comparison" aria-pressed="${state.compare.includes(a.id)}" title="Compare">${icon('scale')}</button><button data-save="${a.id}" class="${state.saved.has(a.id)?'selected':''}" aria-label="${state.saved.has(a.id)?'Unsave':'Save'} ${esc(title(a))}" aria-pressed="${state.saved.has(a.id)}" title="Save app">${icon(state.saved.has(a.id)?'bookmark-check':'bookmark')}</button></div></div></article>`;}
function empty(heading, copy, href='/explore', label='Explore the library', name='search') {return `<div class="empty-state">${icon(name)}<h2>${esc(heading)}</h2><p>${esc(copy)}</p><a href="${href}" class="primary-button" data-nav>${esc(label)}</a></div>`;}
function pageTitle(heading, copy, eyebrow='YOUR NEXT BUILD STARTS HERE') {return `<header class="page-title"><div class="intro-topline">${icon('sparkles')}${esc(eyebrow)}</div><h1>${esc(heading)}</h1><p>${esc(copy)}</p></header>`;}
function themesMarkup() {return Object.entries(themes).map(([name,color])=>`<button class="theme-swatch" data-theme-choice="${name}" aria-label="Use ${name} theme" aria-pressed="${document.documentElement.dataset.theme===name}"><span style="background:${color}">${document.documentElement.dataset.theme===name?icon('check'):''}</span><small>${name[0].toUpperCase()+name.slice(1)}</small></button>`).join('');}
function renderThemes() {$('#header-themes').innerHTML=themesMarkup();$('#rail-themes').innerHTML=themesMarkup();icons();}
async function setTheme(name) {
  if (!(name in themes)) return;
  document.documentElement.dataset.theme=name;
  try {localStorage.setItem('atlas-theme',name);} catch {}
  renderThemes();
  if(state.user) try {await api('/api/preferences',{method:'POST',body:JSON.stringify({theme:name})});state.user.theme=name;} catch(error) {toast(`Theme changed locally. ${error.message}`);}
}
function renderSidebar() {
  const order=['Starter Agents','Advanced Agents','Multi-Agent Teams','RAG & Knowledge','Voice AI','MCP Integrations','Agent Skills','Generative UI','Memory & Chat','Developer Tools','Always-on Agents','Game Agents','Framework Courses'];
  state.categories.sort((a,b)=>order.indexOf(a.name)-order.indexOf(b.name));
  $('#library-count').textContent=`${state.apps.length} open-source projects`;
  $('#category-nav').innerHTML=state.categories.map(c=>`<a href="/explore?category=${encodeURIComponent(c.name)}" data-nav data-category="${esc(c.name)}">${icon(c.icon)}${esc(c.name)}<span>${c.count}</span></a>`).join('');
  $('#saved-count').textContent=state.user?state.saved.size:'';
}
function renderLaunchpad() {
  const app=state.apps.find(a=>a.slug==='ai-data-analysis-agent') || state.apps[0];
  if(!app) return;
  $('#launch-card').innerHTML=`<span class="label-pill">A GREAT PLACE TO START</span><div class="launch-identity"><div class="app-icon">${icon(appIcon(app))}</div><div><h3>${esc(title(app))}</h3>${difficulty(app)}</div></div><p>Turn your data into answers.<br>Ask questions in plain English.</p><a href="/apps/${esc(app.slug)}" data-nav class="primary-button">${icon('play')}Explore this app</a>`;
}
function updateNavigation() {
  const route=location.pathname.split('/')[1]||'discover';
  $$('[data-route]').forEach(a=>{a.classList.toggle('active',a.dataset.route===route);if(a.dataset.route===route) a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  const category=new URLSearchParams(location.search).get('category');
  $$('[data-category]').forEach(a=>{a.classList.toggle('active',a.dataset.category===category);if(a.dataset.category===category)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
  $('#compare-count').hidden=!state.compare.length;$('#compare-count').textContent=state.compare.length;
  $('#saved-count').textContent=state.user?state.saved.size:'';
  $('#admin-nav').hidden=!state.user?.is_admin;
  $('#profile-link').setAttribute('aria-label',state.user?`${state.user.name}'s workspace`:'Sign in to your workspace');
}
function featured() {
  const slugs=['ai-data-analysis-agent','ai-travel-agent','ai-blog-to-podcast-agent','openai-research-agent','web-scraping-ai-agent','mixture-of-agents'];
  const items=slugs.map(s=>state.apps.find(a=>a.slug===s)).filter(Boolean);
  for(const app of state.apps) if(items.length<6&&!items.includes(app)&&app.category==='Starter Agents')items.push(app);
  return items;
}
function discover() {
  const count=state.apps.length;
  return `<section class="hero"><div class="intro-topline">${icon('sparkles')}OPEN-SOURCE FOUNDATIONS. YOUR NEXT POSSIBILITY.</div><h1>Discover AI projects.<br>Build your business idea<span class="hero-period">.</span></h1><p class="hero-copy">Explore practical open-source projects, understand what they do,<br class="desktop-break"> and discover what you could build next.</p><div class="detail-actions"><a href="/explore" data-nav class="primary-button">${icon('compass')}Explore and build it yourself</a><a href="/saas-builder" data-nav class="secondary-button">${icon('lightbulb')}Explore your business idea</a></div><div class="mobile-search"><label>${icon('search')}<input id="mobile-search" type="search" placeholder="Search the project library…" aria-label="Search projects"></label></div><div class="quick-filters"><a href="/explore" data-nav class="filter-chip active">${icon('layout-grid')}All apps</a><a href="/explore?difficulty=Beginner" data-nav class="filter-chip">${icon('smile')}Beginner friendly</a><a href="/explore?technology=Ollama" data-nav class="filter-chip">${icon('laptop')}Local models</a><a href="/explore?category=RAG%20%26%20Knowledge" data-nav class="filter-chip">${icon('database')}RAG</a><a href="/explore?q=agent" data-nav class="filter-chip">${icon('bot')}Agents</a><a href="/explore?q=multimodal" data-nav class="filter-chip">${icon('image')}Multimodal</a></div></section><section><div class="section-header">${icon('star')}<h2>Popular starting points</h2><a href="/explore" class="text-link" data-nav>View all ${icon('layout-grid')}</a></div><div class="cards">${featured().map(card).join('')}</div></section><div class="library-stats"><span>${icon('boxes')}${count} projects</span><span>${icon('grid-2x2')}${state.categories.length} categories</span><span>${icon('code-xml')}Open source</span><span>${icon('list-filter')}Find your fit</span></div><p class="discovery-note">${icon('circle-check')}Real projects. Original source guides. A starting point for something of your own.</p><section class="below-fold"><div class="path-banner"><span class="mini-icon">${icon('route')}</span><div><h3>New to building with AI?</h3><p>A few small projects can take you a long way.</p></div><a href="/learning-paths" data-nav class="text-link">Explore learning paths ${icon('graduation-cap')}</a></div></section>${serviceSection()}`;
}
function filteredApps() {
  const p=new URLSearchParams(location.search),q=(p.get('q')||'').trim().toLowerCase();
  let items=state.apps.filter(a=>(!q||`${a.name} ${title(a)} ${a.synopsis} ${a.technologies.join(' ')}`.toLowerCase().includes(q))&&(!p.get('category')||a.category===p.get('category'))&&(!p.get('difficulty')||a.difficulty===p.get('difficulty'))&&(!p.get('technology')||a.technologies.includes(p.get('technology'))));
  if(p.get('sort')==='name')items.sort((a,b)=>title(a).localeCompare(title(b)));
  if(p.get('sort')==='difficulty')items.sort((a,b)=>['Beginner','Intermediate','Advanced'].indexOf(a.difficulty)-['Beginner','Intermediate','Advanced'].indexOf(b.difficulty));
  return items;
}
function options(values, selected, first) {return `<option value="">${first}</option>`+values.map(v=>`<option value="${esc(v)}" ${v===selected?'selected':''}>${esc(v)}</option>`).join('');}
function explore() {
  const p=new URLSearchParams(location.search),items=filteredApps();
  const techs=[...new Set(state.apps.flatMap(a=>a.technologies))].sort();
  return `${pageTitle(p.get('category')||'Explore the AI library',p.get('q')?`Search results for “${p.get('q')}”`:'Find the right starting point for what you want to build.','LESS SEARCHING. MORE BUILDING.')}<div class="mobile-search"><label>${icon('search')}<input id="mobile-search" type="search" placeholder="Search the project library…" value="${esc(p.get('q')||'')}" aria-label="Search projects"></label></div><div class="toolbar"><label>Level<select id="difficulty-filter" data-filter="difficulty" aria-label="Filter by difficulty">${options(['Beginner','Intermediate','Advanced'],p.get('difficulty'),'All levels')}</select></label><label>Stack<select id="technology-filter" data-filter="technology" aria-label="Filter by technology">${options(techs,p.get('technology'),'All technologies')}</select></label><label>Sort<select data-filter="sort" aria-label="Sort projects">${options(['name','difficulty'],p.get('sort'),'Recommended').replace('>name<','>A to Z<').replace('>difficulty<','>Difficulty<')}</select></label><div class="view-controls"><button class="icon-button ${state.view==='grid'?'active':''}" data-view="grid" aria-label="Grid view" aria-pressed="${state.view==='grid'}">${icon('layout-grid')}</button><button class="icon-button ${state.view==='list'?'active':''}" data-view="list" aria-label="List view" aria-pressed="${state.view==='list'}">${icon('list')}</button></div></div><div class="result-heading"><span>${items.length} ${items.length===1?'project':'projects'} to explore</span>${location.search?'<button id="clear-filters">Clear filters</button>':''}</div>${items.length?`<div class="cards ${state.view==='list'?'list':''}">${items.slice(0,state.limit).map(card).join('')}</div>${items.length>state.limit?`<button id="load-more" class="secondary-button load-more">Show more projects (${items.length-state.limit} remaining)</button>`:''}`:empty('No projects found','Try a broader search or clear your filters. Your next idea is still in here.','/explore','Clear filters')}`;
}
function listSection(heading, name, items, fallback) {return `<section class="content-panel"><h2>${icon(name)}${heading}</h2>${items.length?`<ul>${items.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:`<p>${fallback}</p>`}</section>`;}
async function appDetail(slug) {
  const a=await api('/api/apps/'+encodeURIComponent(slug));
  let recent=store.get('atlas-recent',[]);if(!Array.isArray(recent))recent=[];
  store.set('atlas-recent',[a.id,...recent.filter(id=>id!==a.id)].slice(0,12));
  const progress=state.progress.find(x=>x.app_id===a.id);
  return `<nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/" data-nav>Discover</a>${icon('chevron-right')}<a href="/explore?category=${encodeURIComponent(a.category)}" data-nav>${esc(a.category)}</a>${icon('chevron-right')}<span>${esc(title(a))}</span></nav><section class="detail-hero"><div class="detail-title"><div class="app-icon">${icon(appIcon(a))}</div><div><span class="category-pill">${esc(a.category)}</span><h1>${esc(title(a))}</h1>${difficulty(a)}</div></div><p>${esc(a.synopsis)}</p><div class="detail-actions"><a href="${esc(a.github_url)}" target="_blank" rel="noopener noreferrer" class="primary-button">${icon('github')}View source project</a><button data-save="${a.id}" class="secondary-button">${icon(state.saved.has(a.id)?'bookmark-check':'bookmark')}${state.saved.has(a.id)?'Saved to workspace':'Save app'}</button><button data-compare="${a.id}" class="secondary-button">${icon('scale')}${state.compare.includes(a.id)?'Remove comparison':'Add to compare'}</button><button data-contact="${a.id}" class="secondary-button">${icon('message-square')}Contact Developer</button><a href="/saas-builder?app=${a.id}" data-nav class="text-link">Explore a business idea</a></div></section><nav class="detail-tabs" aria-label="Guide sections"><a href="#overview">Overview</a><a href="#setup">Installation & setup</a><a href="#opportunities">SaaS opportunities</a><a href="#source">Source documentation</a></nav><section class="content-panel" id="overview"><h2>${icon('sparkles')}What does this app do?</h2>${a.description.split('\n\n').map(p=>`<p>${esc(p)}</p>`).join('')}<div class="editorial-note">${icon('info')}Difficulty is an Atlas estimate. ${esc(a.cost_note)}</div></section>${listSection('Key features','list-checks',a.features,'The source does not list a dedicated feature section. Read the overview and original documentation below.')}${listSection('Why use it? Real-world use cases','lightbulb',a.use_cases,'Use the original project description to judge whether it fits your workflow. Dedicated use cases were not listed in the source README.')}<section class="content-panel"><h2>${icon('layers')}Technology stack</h2>${tags(a,30)}<p class="editorial-note">${icon('info')}Detected from mentions in the README. Check requirements in the source before installing.</p></section><section class="content-panel" id="setup"><h2>${icon('terminal')}Installation & setup</h2><p><strong>Prerequisites</strong></p><p>${esc(a.prerequisites||'No separate prerequisites section was found. Check the source documentation for runtime, API keys, and dependencies.')}</p><p class="editorial-note">${icon('shield-check')}The blocks below are quoted from this project's README. Review commands before running them; Atlas has not executed or tested upstream apps.</p>${a.setup.length?a.setup.map((s,i)=>`<div class="code-block"><div class="code-header"><span>${esc(s.language||'shell')} · source excerpt</span><button data-copy="${i}" aria-label="Copy setup block ${i+1}">${icon('copy')}Copy</button></div><pre id="setup-code-${i}"><code>${esc(s.code)}</code></pre></div>`).join(''):`<p>No shell setup blocks were available. <a class="text-link" href="${esc(a.readme_url||a.github_url)}" target="_blank" rel="noopener noreferrer">Read the original source guide ${icon('external-link')}</a></p>`}<div class="detail-actions"><button data-progress="${a.id}" data-status="${progress?.status==='completed'?'started':'completed'}" class="secondary-button">${icon(progress?.status==='completed'?'circle-check':'check')}${progress?.status==='completed'?'Completed · mark as in progress':'Mark this project as completed'}</button></div></section><section class="content-panel" id="opportunities"><h2>${icon('rocket')}What could you build?</h2>${a.saas_ideas.map(p=>`<p>${esc(p)}</p>`).join('')}<p class="editorial-note">${icon('lightbulb')}Atlas brainstorming prompt, not a feature or business outcome claimed by the source.</p></section><section class="content-panel" id="source"><h2>${icon('folder-code')}Important source files</h2>${a.source_files.map(f=>`<a class="source-file" href="${esc(a.source_is_file?a.github_url:a.github_url+'/'+f)}" target="_blank" rel="noopener noreferrer">${esc(f)}</a>`).join('')||'<p>No source file list was available.</p>'}<p class="editorial-note">${icon('git-commit-horizontal')}Snapshot: ${esc(a.source_sha.slice(0,12))} · ${esc(a.source_status==='verified'?'README retrieved':'README missing; verify at source')}</p><details><summary>Read the original README as plain text</summary><pre>${esc(a.readme||'No README was found for this project.')}</pre></details></section>`;
}
function authPage(register=false) {
  return `<section class="auth-card"><div class="app-icon">${icon(register?'sparkles':'fingerprint')}</div><h1>${register?'Make room for your ideas.':'Welcome back, builder.'}</h1><p>${register?'Save your favorites, track your progress, and make the Atlas yours.':'Your saved projects and next big idea are waiting.'}</p><form id="auth-form" data-mode="${register?'register':'login'}">${register?'<label>Your name<input name="name" autocomplete="name" placeholder="Alex Morgan" required maxlength="80"></label>':''}<label>Email address<input type="email" name="email" autocomplete="email" placeholder="you@example.com" required maxlength="254"></label><label>Password<input type="password" name="password" autocomplete="${register?'new-password':'current-password'}" placeholder="At least 10 characters" required minlength="10" maxlength="128"></label><p class="form-error" id="auth-error" role="alert"></p><button type="submit" class="primary-button">${register?'Create your account':'Sign in'} ${icon(register?'user-plus':'log-in')}</button></form><p class="auth-switch">${register?'Already have an account? <a href="/login'+esc(location.search)+'" data-nav>Sign in</a>':'New to the Atlas? <a href="/register'+esc(location.search)+'" data-nav>Create an account</a>'}</p></section>`;
}
function savedPage() {
  return pageTitle('A little collection of possibilities.','Your saved projects, ready when inspiration strikes.','YOUR PERSONAL SHORTLIST')+(!state.user?empty('Keep your next idea close','Sign in to save projects and come back to them on any device.','/login','Sign in to save apps','bookmark'):state.saved.size?`<div class="cards">${state.savedApps.map(card).join('')}</div>`:empty('Your collection starts with one app','Tap the bookmark on a project that catches your eye.','/explore','Find your first favorite','bookmark'));
}
function comparePage() {
  const apps=state.compare.map(appById).filter(Boolean);
  return pageTitle('Find the right fit.','Compare up to 3 projects before you choose what to build.','A CLOSER LOOK, SIDE BY SIDE')+(apps.length?`<div class="compare-table" style="--columns:${apps.length}">${apps.map(a=>`<article class="compare-column"><div class="compare-cell"><button class="icon-button compare-remove" data-compare="${a.id}" aria-label="Remove ${esc(title(a))} from comparison">${icon('x')}</button><div class="app-icon">${icon(appIcon(a))}</div><h2>${esc(title(a))}</h2><a href="/apps/${esc(a.slug)}" data-nav class="text-link">View full guide ${icon('book-open')}</a></div><div class="compare-cell"><span class="eyebrow">WHAT IT DOES</span><p>${esc(a.synopsis)}</p></div><div class="compare-cell"><span class="eyebrow">DIFFICULTY · ATLAS ESTIMATE</span>${difficulty(a)}</div><div class="compare-cell"><span class="eyebrow">TECHNOLOGIES MENTIONED</span>${tags(a,30)}</div><div class="compare-cell"><span class="eyebrow">CATEGORY</span><p>${esc(a.category)}</p></div><div class="compare-cell"><span class="eyebrow">RUNNING COST</span><p>Varies by model and hosting. Review the source prerequisites.</p></div><div class="compare-cell"><button class="secondary-button" data-contact="${a.id}">${icon('message-square')}Contact Developer</button></div></article>`).join('')}</div><a href="/explore" data-nav class="secondary-button load-more">${icon('plus')}Find another project</a>`:empty('Good ideas deserve a closer look','Use the scale icon on any project card to add it here.','/explore','Find projects to compare','scale'));
}
function learningPaths() {
  const paths=[{name:'Your first AI app',subtitle:'Get comfortable with a small, practical project.',icon:'sprout',slugs:['ai-data-analysis-agent','ai-travel-agent','ai-blog-to-podcast-agent']},{name:'From documents to answers',subtitle:'Explore retrieval, local models, and grounded answers.',icon:'book-open',slugs:['rag-chain','local-rag-agent','agentic-rag-with-reasoning']},{name:'Build with agent teams',subtitle:'Move from a focused agent to collaborative workflows.',icon:'network',slugs:['openai-research-agent','ai-finance-agent-team','ai-teaching-agent-team']}];
  return pageTitle('Small steps. Real progress.','A few thoughtful project sequences to help you learn by building.','CHOOSE YOUR OWN STARTING POINT')+`<p class="editorial-note">${icon('info')}These are Atlas learning suggestions, not official courses or guarantees. Open each guide to check its requirements.</p><div class="learning-cards below-fold">${paths.map(p=>`<section class="learning-card"><div class="learning-card-heading"><div class="app-icon">${icon(p.icon)}</div><div><h2>${p.name}</h2><p>${p.subtitle}</p></div></div>${p.slugs.map(s=>state.apps.find(a=>a.slug===s)).filter(Boolean).map((a,i)=>`<div class="learning-step"><span>${state.progress.some(x=>x.app_id===a.id&&x.status==='completed')?icon('check'):i+1}</span><div><h3>${esc(title(a))}</h3><p>${esc(a.difficulty)} · ${esc(a.technologies.slice(0,2).join(' + '))}</p></div><a href="/apps/${esc(a.slug)}" data-nav class="text-link">Open guide ${icon('book-open')}</a></div>`).join('')}</section>`).join('')}</div>`;
}
function dashboard() {
  if(!state.user)return pageTitle('Your own corner of the Atlas.','One place for your projects, progress, and preferences.')+empty('Build your personal workspace','Sign in to bring your saved apps and learning progress together.','/login','Sign in to your workspace','layout-dashboard');
  const completed=state.progress.filter(p=>p.status==='completed');
  return `<div class="dashboard-heading">${pageTitle(`Welcome, ${state.user.name.split(' ')[0]}.`,'Every useful project starts with a little curiosity.','YOUR BUILDER WORKSPACE')}<button class="secondary-button" id="logout-button">${icon('log-out')}Sign out</button></div><div class="account-stats"><div class="account-stat"><strong>${state.saved.size}</strong><span>Saved projects</span></div><div class="account-stat"><strong>${completed.length}</strong><span>Completed</span></div><div class="account-stat"><strong>${state.progress.filter(p=>p.status==='started').length}</strong><span>In progress</span></div></div><div class="detail-actions below-fold"><a href="/build-plans" data-nav class="primary-button">${icon('route')}Your development roadmaps</a><a href="/saas-builder" data-nav class="secondary-button">Plan a business idea</a></div><div class="section-header"><h2>Your learning journey</h2></div>${state.progress.length?`<div class="cards">${state.progress.map(p=>appById(p.app_id)).filter(Boolean).map(card).join('')}</div>`:empty('Your next chapter is unwritten','Explore a learning path and mark a project complete from its guide.','/learning-paths','Choose a learning path','graduation-cap')}<section class="content-panel below-fold"><h2>${icon('user-round')}Account details</h2><p>${esc(state.user.name)} · ${esc(state.user.email)}</p><p>Your selected theme is saved to this account.</p>${state.user.is_admin?'<a href="/admin/leads" data-nav class="primary-button">Manage developer enquiries</a>':''}</section>`;
}
async function render() {
  const generation=++state.loading, path=location.pathname;
  updateNavigation();
  $('#header-search').value=new URLSearchParams(location.search).get('q')||'';
  let html;
  try {
    if(path.startsWith('/apps/')) {
      $('#main').innerHTML='<div class="loading-state"><span class="loader"></span><p>Opening the source guide…</p></div>';
      html=await appDetail(decodeURIComponent(path.slice(6)));
    } else if(path==='/') html=discover();
    else if(path==='/explore') html=explore();
    else if(path==='/learning-paths') html=learningPaths();
    else if(path==='/compare') html=comparePage();
    else if(path==='/saved') html=savedPage();
    else if(path==='/saas-builder') html=builderPage();
    else if(path==='/build-plans'||/^\/build-plans\/\d+$/.test(path)) html=await buildPlansPage();
    else if(path==='/admin/leads') html=await leadsPage();
    else if(path==='/privacy') html=privacyPage();
    else if(path==='/login'||path==='/register') html=state.user?dashboard():authPage(path==='/register');
    else if(path==='/dashboard') html=dashboard();
    else html=empty('This corner is still unmapped','Find a project in the library instead.');
  } catch(error) {html=empty('We couldn’t open this guide',error.message);}
  if(generation!==state.loading)return;
  $('#main').innerHTML=html;icons();
  document.title=(path==='/'?'AI App Atlas · Discover AI projects. Build your business idea.':`${$('#main h1')?.textContent||'Explore'} · AI App Atlas`);
}
function closeSidebar() {$('#sidebar').classList.remove('open');$('#sidebar-scrim').hidden=true;$('#menu-toggle').setAttribute('aria-expanded','false');}
function setFilter(key,value) {const p=new URLSearchParams(location.search);if(value)p.set(key,value);else p.delete(key);state.limit=18;go('/explore'+(p.size?'?'+p:''));}
async function refreshWorkspace() {
  if(!state.user){state.saved=new Set();state.savedApps=[];state.progress=[];return;}
  const [saved,progress]=await Promise.all([api('/api/saved'),api('/api/progress')]);
  state.saved=new Set(saved.map(a=>a.id));state.savedApps=saved;state.progress=progress;
}
async function handleAction(button) {
  if(button.dataset.themeChoice) return setTheme(button.dataset.themeChoice);
  if(button.dataset.compare) {
    const id=Number(button.dataset.compare);
    if(state.compare.includes(id))state.compare=state.compare.filter(x=>x!==id);
    else {if(state.compare.length>=3)return toast('Compare up to 3 projects. Remove one to add another.');state.compare.push(id);toast('Added to comparison. Open Compare to see your shortlist.');}
    store.set('atlas-compare',state.compare);return render();
  }
  if(button.dataset.save) {
    if(!state.user){toast('Sign in to keep your saved projects together.');return go('/login');}
    const id=Number(button.dataset.save),saved=state.saved.has(id);button.disabled=true;
    try {await api('/api/saved/'+id,{method:saved?'DELETE':'POST'});if(saved)state.saved.delete(id);else state.saved.add(id);await refreshWorkspace();toast(saved?'Removed from saved apps.':'Saved to your workspace.');await render();}finally{button.disabled=false;}
  }
  if(button.dataset.progress) {
    if(!state.user){toast('Sign in to track your learning progress.');return go('/login');}
    await api('/api/progress/'+button.dataset.progress,{method:'POST',body:JSON.stringify({status:button.dataset.status})});await refreshWorkspace();toast('Learning progress updated.');return render();
  }
  if(button.dataset.copy!==undefined) {
    const text=$('#setup-code-'+button.dataset.copy)?.textContent||'';
    try {await navigator.clipboard.writeText(text);toast('Setup block copied.');} catch {toast('Select the setup text and copy it with your keyboard.');}
  }
  if(button.dataset.view){state.view=button.dataset.view;return render();}
  if(button.id==='load-more'){state.limit+=18;const y=scrollY;await render();scrollTo(0,y);}
  if(button.id==='clear-filters'){state.limit=18;go('/explore');}
  if(button.id==='logout-button'){await api('/api/auth/logout',{method:'POST'});state.user=null;clearEnquiryDrafts();await refreshWorkspace();toast('You’re signed out. Keep exploring.');go('/');}
}
document.addEventListener('click',event=>{
  const link=event.target.closest('a[data-nav]');
  if(link&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey&&event.button===0){event.preventDefault();state.limit=18;go(link.getAttribute('href'));return;}
  const button=event.target.closest('button');if(button)handleAction(button).catch(error=>toast(error.message));
  if(!event.target.closest('.theme-wrap')){$('#theme-popover').hidden=true;$('#theme-toggle').setAttribute('aria-expanded','false');}
});
document.addEventListener('change',event=>{if(event.target.dataset.filter)setFilter(event.target.dataset.filter,event.target.value);});
document.addEventListener('input',event=>{
  if(!['header-search','mobile-search'].includes(event.target.id))return;
  clearTimeout(searchTimer);const value=event.target.value;
  searchTimer=setTimeout(()=>{const focused=event.target.id,position=event.target.selectionStart;setFilter('q',value);if(focused==='mobile-search'){const input=$('#mobile-search');if(input){input.focus();try{input.setSelectionRange(position,position);}catch{}}}},250);
});
document.addEventListener('submit',async event=>{
  if(event.target.id!=='auth-form')return;event.preventDefault();
  const form=event.target,button=$('button[type=submit]',form);button.disabled=true;$('#auth-error').textContent='';
  try {state.user=await api('/api/auth/'+form.dataset.mode,{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(form)))});await refreshWorkspace();await setTheme(state.user.theme);const next=new URLSearchParams(location.search).get('next');go(next&&/^\/build-plans(?:\?|\/|$)/.test(next)?next:'/dashboard');toast(form.dataset.mode==='register'?'Your workspace is ready.':'Welcome back.');}
  catch(error){$('#auth-error').textContent=error.message;}finally{button.disabled=false;}
});
$('#theme-toggle').addEventListener('click',()=>{const hidden=$('#theme-popover').hidden;$('#theme-popover').hidden=!hidden;$('#theme-toggle').setAttribute('aria-expanded',String(hidden));if(hidden)$('#header-themes button').focus();});
$('#menu-toggle').addEventListener('click',()=>{const opened=$('#sidebar').classList.toggle('open');$('#sidebar-scrim').hidden=!opened;$('#menu-toggle').setAttribute('aria-expanded',String(opened));});
$('#sidebar-scrim').addEventListener('click',closeSidebar);
$('#recent-button').addEventListener('click',()=>{
  let ids=store.get('atlas-recent',[]);if(!Array.isArray(ids))ids=[];
  const recent=ids.map(appById).filter(Boolean);
  $('#recent-list').innerHTML=recent.length?recent.map(a=>`<a class="recent-item" href="/apps/${esc(a.slug)}" data-nav><div class="app-icon">${icon(appIcon(a))}</div><div><strong>${esc(title(a))}</strong><small>${esc(a.category)}</small></div></a>`).join(''):'<p class="hero-copy">Open a project guide and you’ll find it here next time.</p>';
  icons();$('#recent-dialog').showModal();
});
$('#close-recent').addEventListener('click',()=>$('#recent-dialog').close());
$('#recent-dialog').addEventListener('click',event=>{if(event.target.closest('a'))$('#recent-dialog').close();});
document.addEventListener('keydown',event=>{if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){event.preventDefault();($('#header-search').offsetParent?$('#header-search'):$('#mobile-search'))?.focus();}if(event.key==='Escape'){closeSidebar();$('#theme-popover').hidden=true;$('#theme-toggle').setAttribute('aria-expanded','false');}});
window.addEventListener('popstate',()=>{closeSidebar();render();});
async function boot() {
  renderThemes();
  try {
    const [apps,categories,user]=await Promise.all([api('/api/apps?limit=1000'),api('/api/categories'),api('/api/auth/me').catch(error=>{if(error.status===401)return null;throw error;})]);
    state.apps=apps.items;state.categories=categories;state.user=user;state.compare=state.compare.filter(id=>appById(id));
    await refreshWorkspace();if(user)await setTheme(user.theme);
    renderSidebar();renderLaunchpad();await render();icons();
  } catch(error){$('#main').innerHTML=empty('The Atlas couldn’t load',error.message,'/','Try again','wifi-off');icons();}
}
boot();
