"""Import README data as inert text. No upstream command is ever executed."""
import concurrent.futures
import datetime
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/catalog'
REPO = 'shubhamsaboo/awesome-llm-apps'
GROUPS = {
    'starter_ai_agents': ('Starter Agents', 'play', 'Beginner'),
    'advanced_ai_agents': ('Advanced Agents', 'sparkles', 'Advanced'),
    'rag_tutorials': ('RAG & Knowledge', 'book-open', 'Intermediate'),
    'voice_ai_agents': ('Voice AI', 'mic', 'Intermediate'),
    'mcp_ai_agents': ('MCP Integrations', 'puzzle', 'Intermediate'),
    'agent_skills': ('Agent Skills', 'zap', 'Intermediate'),
    'generative_ui_agents': ('Generative UI', 'monitor', 'Intermediate'),
    'always_on_agents': ('Always-on Agents', 'radio', 'Advanced'),
    'ai_agent_framework_crash_course': ('Framework Courses', 'graduation-cap', 'Beginner'),
    'advanced_llm_apps': ('Developer Tools', 'wrench', 'Intermediate'),
}

def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'AI-App-Atlas'})
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read().decode('utf-8', errors='replace')

def plain(text):
    text = re.sub(r'!\[[^\]]*\]\([^)]*\)', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r'[*`_#]', '', text)
    return re.sub(r'\s+', ' ', text).strip()

def section(md, words):
    lines, result, active, level = md.splitlines(), [], False, 0
    fenced = False
    for line in lines:
        if line.startswith('```'): fenced = not fenced
        heading = re.match(r'^(#{1,6})\s+(.+)', line) if not fenced else None
        if heading:
            if active and len(heading[1]) <= level: break
            if not active and any(w in heading[2].lower() for w in words):
                active, level = True, len(heading[1]); continue
        if active: result.append(line)
    return '\n'.join(result).strip()

def bullets(text):
    return [plain(re.sub(r'^\s*(?:[-*+] |\d+\.\s*)', '', x)) for x in text.splitlines()
            if re.match(r'^\s*(?:[-*+] |\d+\.\s*)', x)][:10]

def classify(path):
    cat, icon, difficulty = GROUPS[path.split('/')[0]]
    if '/agent_teams/' in path: cat, icon = 'Multi-Agent Teams', 'users'
    if '/autonomous_game' in path: cat, icon = 'Game Agents', 'gamepad-2'
    if 'memory' in path or '/chat_with_' in path or '/chat-with-' in path: cat, icon = 'Memory & Chat', 'messages-square'
    return cat, icon, difficulty

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tree = json.loads(fetch(f'https://api.github.com/repos/{REPO}/git/trees/main?recursive=1'))
    if tree.get('truncated'): raise RuntimeError('GitHub tree is truncated; refusing incomplete import')
    sha, entries = tree['sha'], tree['tree']
    (OUT / 'source-tree.json').write_text(json.dumps(tree))
    paths = [x['path'] for x in entries if x['type'] == 'blob']
    readmes = [p for p in paths if p.lower().endswith('/readme.md') and p.split('/')[0] in GROUPS]
    downloads = ['README.md', 'LICENSE'] + readmes
    failures, sources = [], {}
    def download(path):
        for attempt in range(3):
            try: return path, fetch(f'https://raw.githubusercontent.com/{REPO}/{sha}/{path}')
            except Exception as exc:
                if attempt == 2: return path, exc
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        for path, value in pool.map(download, downloads):
            if isinstance(value, Exception): failures.append({'path': path, 'error': str(value)})
            else:
                sources[path] = value
                dest = OUT / 'readmes' / path; dest.parent.mkdir(parents=True, exist_ok=True); dest.write_text(value)
    root = sources.get('README.md', '')
    # Infrastructure and internal sub-app README files are retained as documentation,
    # not misrepresented as independent top-level projects.
    excluded_parts = {'backend', 'frontend', 'client', 'web', '.agent', 'evals', 'apps'}
    containers = {'agent_skills', 'generative_ui_agents', 'advanced_llm_apps/llm_optimization_tools'}
    candidates = [p for p in readmes if not (set(p.split('/')[1:-1]) & excluded_parts)
                  and str(Path(p).parent) not in containers]
    projects = {str(Path(p).parent): p for p in candidates}
    # Catch source-bearing directories without any README. Associate files with
    # their closest README ancestor, and report uncovered directories explicitly.
    missing = set()
    for p in paths:
        if p.split('/')[0] not in GROUPS or not p.endswith(('.py', '.ipynb', 'SKILL.md')): continue
        folder = str(Path(p).parent)
        if any(folder == d or folder.startswith(d + '/') for d in projects): continue
        if set(p.split('/')) & {'.github', 'tests', 'evals', 'scripts', 'assets', '__pycache__'}: continue
        missing.add(folder)
    # Missing README projects still appear with file provenance and a clear gap.
    for folder in sorted(missing):
        direct_scripts = [p for p in paths if str(Path(p).parent) == folder and p.endswith('.py')]
        has_documented_children = any(d.startswith(folder + '/') for d in projects)
        if has_documented_children and len(direct_scripts) > 1:
            # A container can also hold several independent single-file examples.
            for script in direct_scripts: projects.setdefault(script, None)
        else: projects.setdefault(folder, None)
    records = []
    techs = {'Python': r'\bpython\b|\.py\b', 'Streamlit': r'streamlit', 'OpenAI': r'openai|gpt-4|gpt-5',
             'Agno': r'\bagno\b', 'LangChain': r'langchain', 'LangGraph': r'langgraph',
             'Gemini': r'gemini', 'Ollama': r'ollama', 'Qdrant': r'qdrant', 'CrewAI': r'crewai',
             'FastAPI': r'fastapi', 'Pandas': r'pandas', 'MCP': r'\bmcp\b', 'Claude': r'claude|anthropic',
             'SQLite': r'sqlite', 'React': r'\breact\b', 'Next.js': r'next\.js', 'Docker': r'docker',
             'BeautifulSoup': r'beautifulsoup', 'ElevenLabs': r'elevenlabs', 'Google ADK': r'google.adk|google adk'}
    for folder, readme in sorted(projects.items()):
        md = sources.get(readme, '')
        heading = re.search(r'^#\s+(.+)', md, re.M)
        standalone = folder.endswith(('.py', '.ipynb'))
        basename = Path(folder).stem if standalone else Path(folder).name
        title = plain(heading[1]) if heading else basename.replace('_', ' ').replace('-', ' ').title()
        title = re.sub(r'^[^\w]+', '', title).strip() or Path(folder).name
        # Prefer the upstream index synopsis, otherwise a prose paragraph.
        synopsis = ''
        for line in root.splitlines():
            if folder in line:
                match = re.search(r'\)\s*(?:[-–—:])\s*(.+)', line)
                if match: synopsis = plain(match[1]); break
        paragraphs = re.split(r'\n\s*\n', md)
        prose = [plain(p) for p in paragraphs if p.strip() and not re.match(r'\s*[#|<!`*\-\[]', p)
                 and len(plain(p)) > 45 and not p.lstrip().startswith(('pip ', 'git ', 'cd '))]
        synopsis = synopsis or (prose[0] if prose else 'Source project available. A README synopsis was not available in this snapshot.')
        cat, icon, difficulty = classify(folder)
        files = [p[len(folder)+1:] for p in paths if p.startswith(folder + '/')]
        source_files = [Path(folder).name] if standalone else [p for p in files if p.endswith(('.py', '.ipynb', 'requirements.txt', 'package.json', 'SKILL.md'))]
        setup = section(md, ['getting started', 'installation', 'setup', 'quick start', 'how to run', 'usage'])
        code = re.findall(r'```([^\n]*)\n([\s\S]*?)```', setup or md)
        commands = [{'language': lang.strip(), 'code': value.strip()} for lang, value in code
                    if lang.strip().lower() in ('bash','sh','shell','console','zsh','powershell','')][:12]
        features = bullets(section(md, ['features', 'capabilities']))
        uses = bullets(section(md, ['use cases', 'use-cases', 'applications']))
        prereq = section(md, ['prerequisites', 'requirements'])
        tags = [name for name, pattern in techs.items() if re.search(pattern, md, re.I)]
        slug = re.sub(r'[^a-z0-9]+', '-', basename.lower()).strip('-')
        if any(a['slug'] == slug for a in records): slug = re.sub(r'[^a-z0-9]+', '-', folder.lower()).strip('-')
        records.append({'slug': slug, 'name': title[:180], 'synopsis': synopsis[:500],
            'description': '\n\n'.join(prose[:3])[:3500] or synopsis, 'category': cat, 'icon': icon,
            'difficulty': difficulty, 'difficulty_note': 'Editorial estimate based on the upstream category; not an upstream rating.',
            'technologies': tags, 'features': features, 'use_cases': uses, 'prerequisites': plain(prereq)[:2000],
            'setup': commands, 'setup_context': plain(setup)[:3000], 'source_files': source_files[:30],
            'source_path': folder, 'source_is_file': standalone,
            'github_url': f'https://github.com/{REPO}/{"blob" if standalone else "tree"}/{sha}/{folder}',
            'readme_url': f'https://github.com/{REPO}/blob/{sha}/{readme}' if readme else None,
            'readme': md, 'source_sha': sha, 'source_status': 'verified' if md else 'missing-readme',
            'saas_ideas': [f'Explore a focused {cat.lower()} tool for one customer workflow. Validate demand, licensing, privacy, and operating costs before building.'],
            'cost_note': 'API and hosting costs vary. Check the source prerequisites; open source does not mean free to run.'})
    records.sort(key=lambda a: (0 if a['slug'] == 'ai-data-analysis-agent' else 1, a['name']))
    (OUT / 'catalog.json').write_text(json.dumps(records, ensure_ascii=False, indent=2))
    report = {'source_repository': REPO, 'source_sha': sha, 'fetched_at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'tree_truncated': False, 'tree_files': len(paths), 'readmes_found': len(readmes),
              'readmes_downloaded': sum(p in sources for p in readmes), 'projects': len(records),
              'missing_readme_projects': sorted(a['source_path'] for a in records if a['source_status'] != 'verified'), 'download_failures': failures,
              'external_projects_not_imported': [{'name': plain(re.search(r'\[([^\]]+)\]', line)[1]),
                   'url': re.search(r'\]\(([^)]+)\)', line)[1], 'reason': 'External repository; not part of this source tree.'}
                  for line in root.splitlines() if '↗ external' in line and re.search(r'\[([^\]]+)\]\(([^)]+)\)', line)],
              'supporting_documentation': [p for p in readmes if p not in candidates],
              'method': 'All project README directories plus source-bearing directories without a README ancestor. Internal app/client/frontend/backend/eval READMEs retained as supporting documentation. Course subprojects are included. No upstream code was executed.'}
    (OUT / 'import-report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ['supporting_documentation','method']}, indent=2))

if __name__ == '__main__': main()
