"""Additive SQLite upgrades. Run before ORM queries; never recreate customer tables."""
from sqlalchemy import inspect

LEAD_COLUMNS = {
    'project_scope': "TEXT NOT NULL DEFAULT ''",
    'technology_preferences': "VARCHAR(500) NOT NULL DEFAULT ''",
    'build_plan_id': 'INTEGER REFERENCES saas_build_plans(id) ON DELETE SET NULL',
    'build_plan_snapshot': "JSON NOT NULL DEFAULT '{}'",
    'selected_projects': "JSON NOT NULL DEFAULT '[]'",
    'consent_at': 'DATETIME',
    'consent_version': "VARCHAR(40) NOT NULL DEFAULT 'phase21-legacy'",
    'consent_text': "TEXT NOT NULL DEFAULT ''",
    'qualification_status': "VARCHAR(30) NOT NULL DEFAULT 'needs_review'",
    'qualification_notes': "TEXT NOT NULL DEFAULT ''",
    'quote_status': "VARCHAR(20) NOT NULL DEFAULT 'draft'",
    'quote_description': "TEXT NOT NULL DEFAULT ''",
    'quote_sent_at': 'DATETIME',
    'quote_was_sent': 'BOOLEAN NOT NULL DEFAULT 0',
    'revision': 'INTEGER NOT NULL DEFAULT 1',
}

def upgrade(engine):
    # BEGIN IMMEDIATE also serializes simultaneous worker startups. DDL and backfills
    # share one explicit transaction, including when Python sqlite uses legacy mode.
    with engine.connect() as connection:
        connection.exec_driver_sql('BEGIN IMMEDIATE')
        try:
            columns = {c['name'] for c in inspect(connection).get_columns('developer_leads')}
            for name, ddl in LEAD_COLUMNS.items():
                if name not in columns:
                    connection.exec_driver_sql(f'ALTER TABLE developer_leads ADD COLUMN {name} {ddl}')
            if 'qualification_status' not in columns:
                connection.exec_driver_sql("UPDATE developer_leads SET qualification_status='qualified' WHERE status IN ('requirements_gathered','quotation_sent','won')")
            if 'quote_status' not in columns:
                connection.exec_driver_sql("UPDATE developer_leads SET quote_status='sent' WHERE status='quotation_sent'")
            if 'quote_was_sent' not in columns:
                connection.exec_driver_sql("UPDATE developer_leads SET quote_was_sent=1 WHERE status='quotation_sent' OR quote_sent_at IS NOT NULL")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
