"""Explainable lexical matching over the actual catalog, without a provider/API key."""
import math
import re
from collections import Counter

STOP_WORDS = set('a an the and or to of in on for with my our your their it is be are that this from as at by i we want need build create app application platform product tool ai powered saas business solution using users user can should help please would like have into company find across get make use'.split())
GROUPS = {
    'Customer support': {'customer', 'support', 'chatbot', 'ticket', 'helpdesk'},
    'Sales workflows': {'crm', 'sales', 'lead', 'prospect', 'outreach'},
    'Document knowledge': {'document', 'pdf', 'rag', 'retrieval', 'knowledge'},
    'Data analysis': {'analytics', 'analysis', 'data', 'csv', 'excel', 'chart'},
    'Research': {'research', 'researcher', 'report', 'search'},
    'Voice': {'voice', 'audio', 'speech', 'call', 'transcription'},
}

def words(text):
    tokens = set(re.findall(r'[a-z0-9+#]+', text.lower())) - STOP_WORDS
    # Small, transparent normalization, applied equally to idea and source metadata.
    tokens = {'search' if t == 'searches' else t for t in tokens}
    normalized = {t[:-1] if len(t) > 4 and t.endswith('s') and not t.endswith('ss') else t for t in tokens}
    aliases = {'analyze': 'analysis', 'analyse': 'analysis', 'analytics': 'analysis', 'analyzer': 'analysis'}
    return {aliases.get(t, t) for t in normalized}

def evidence_fields(record):
    d = record.data
    return [record.name, record.synopsis, ' '.join(d.get('features', [])),
            ' '.join(d.get('use_cases', [])), ' '.join(d.get('technologies', []))]

def recommend(records, request):
    requested = words(request.business_idea)
    requirements = [name for name, terms in GROUPS.items() if requested & terms]
    # Expansion increases recall only; source phrases remain visible in the explanation.
    expanded = set(requested)
    for name in requirements:
        expanded |= GROUPS[name]
    document_words = [set().union(*(words(field) for field in evidence_fields(a))) for a in records]
    frequency = Counter(t for doc in document_words for t in doc)
    ranked = []
    for record, tokens in zip(records, document_words):
        d = record.data
        if request.difficulty and record.difficulty != request.difficulty: continue
        if request.technology and request.technology.lower() not in {t.lower() for t in d.get('technologies', [])}: continue
        direct = requested & tokens
        if not direct: continue
        score = 0.0
        for field, weight in zip(evidence_fields(record), [6, 3, 1, 1, 2]):
            for token in words(field) & expanded:
                score += weight * (1 if token in requested else .2) * math.log(1 + len(records) / (1 + frequency[token]))
        # Reward coverage of the actual requirements rather than one broad overlapping phrase.
        score *= len(direct) / max(len(requested), 1)
        ranked.append((score, record, sorted(direct)))
    ranked.sort(key=lambda x: (-x[0], x[1].id))
    matches = []
    for score, record, direct in ranked[:6]:
        d = record.data
        relevant_features = [f for f in d.get('features', []) if words(f) & expanded][:4]
        reuse = relevant_features or [record.synopsis]
        missing = sorted(requested - set().union(*(words(x) for x in evidence_fields(record))))
        customizations = ['Design the workflow and interface around your business requirements.',
                          'Review source licensing, dependencies, privacy, model costs and deployment needs.']
        if request.industry: customizations.append(f'Adapt terminology, data and workflows for {request.industry}.')
        if request.target_audience: customizations.append(f'Validate the experience with {request.target_audience}.')
        matches.append({
            'application_id': record.id, 'slug': record.slug, 'name': record.name,
            'synopsis': record.synopsis, 'github_url': d['github_url'],
            'source_sha': d.get('source_sha'), 'technologies': d.get('technologies', []),
            'integrations': [t for t in d.get('technologies', []) if t in {
                'OpenAI', 'Anthropic', 'Gemini', 'Groq', 'Ollama', 'Qdrant', 'Pinecone',
                'ChromaDB', 'Supabase', 'PostgreSQL', 'Redis', 'Firecrawl', 'Tavily', 'Exa', 'DuckDuckGo'}],
            'difficulty': record.difficulty, 'ranking_score': round(score, 2),
            'matched_terms': direct,
            'match_reasons': [f'Catalog evidence matches: {", ".join(direct)}.', record.synopsis],
            'reusable_features': reuse,
            'customizations': customizations,
            'missing_features': ['Not verified in this catalog: authentication, tenant isolation, billing, monitoring and production security.'] +
                                ([f'Request terms not evidenced in this project metadata: {", ".join(missing[:12])}.'] if missing else []),
            'commercial_potential': {
                'audience': request.target_audience or 'Choose a specific customer segment and validate its workflow.',
                'offer': 'Explore a paid service around the source capabilities below; this is a business hypothesis.',
                'validation': 'Interview potential customers, confirm willingness to pay, and measure the value of one workflow.',
            },
        })
    return requirements, matches

def roadmap(match, idea):
    return {
        'business_idea': idea, 'project_name': match['name'], 'project_url': match['github_url'],
        'technologies': match['technologies'],
        'notice': 'Planning guidance based on catalog metadata, not a tested implementation, quotation or production-ready SaaS.',
        'phases': [
            {'title': 'Validate the problem and source', 'deliverables': ['Choose one customer workflow and measurable acceptance criteria.', 'Review the original README, license, dependencies and API/data access.']},
            {'title': 'Run a focused prototype', 'deliverables': ['Follow the source setup guide in an isolated development environment.', *[f'Evaluate source capability: {f}' for f in match['reusable_features']]]},
            {'title': 'Build the business workflow', 'deliverables': match['customizations']},
            {'title': 'Add the SaaS foundations', 'deliverables': ['Design account access, roles and tenant data isolation.', 'Add billing only if the validated business model needs it.', *match['missing_features']]},
            {'title': 'Test and launch a small pilot', 'deliverables': ['Test failure cases, privacy controls, costs and output quality with real examples.', 'Add backups, monitoring and deployment automation.', 'Run a limited pilot and use customer feedback to choose the next milestone.']},
        ],
    }
