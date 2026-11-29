import json
from sqlalchemy import select
from .database import ROOT, Session
from .models import Application, Category

def seed_catalog():
    catalog_path = ROOT / 'data/catalog/catalog.json'
    if not catalog_path.exists(): raise RuntimeError('Catalog missing. Run scripts/import_catalog.py first.')
    records = json.loads(catalog_path.read_text())
    with Session.begin() as db:
        categories = {c.name: c for c in db.scalars(select(Category))}
        applications = {a.slug: a for a in db.scalars(select(Application))}
        incoming = {r['slug'] for r in records}
        for slug, previous in applications.items():
            if slug not in incoming:
                previous.data = {**previous.data, 'active': False}
        for record in records:
            name = record['category']
            if name not in categories:
                categories[name] = Category(name=name, icon=record['icon'])
                db.add(categories[name]); db.flush()
            app = applications.get(record['slug'])
            if not app:
                app = Application(slug=record['slug']); db.add(app)
            app.name, app.synopsis = record['name'], record['synopsis']
            app.category_id, app.difficulty = categories[name].id, record['difficulty']
            app.data = {**record, 'active': True}

def serialize(app, detail=False):
    data = dict(app.data)
    if not detail:
        for key in ['readme', 'setup', 'setup_context', 'source_files', 'prerequisites', 'description']:
            data.pop(key, None)
    return {'id': app.id, **data}
