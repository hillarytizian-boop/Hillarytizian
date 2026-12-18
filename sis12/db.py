import json, os
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Text, DateTime, Index
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__ = 'records'
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)
    task_id: Mapped[str] = mapped_column(String(64), index=True, default='')
    scope: Mapped[str] = mapped_column(String(64), index=True, default='default')
    data: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
Index('ix_records_scope_kind_created', Record.scope, Record.kind, Record.created_at)

def make_engine(url=None):
    url = url or os.getenv('DATABASE_URL', 'sqlite:///./sis12.db')
    return create_engine(url, connect_args={'check_same_thread': False} if url.startswith('sqlite') else {}, pool_pre_ping=True)

class Store:
    def __init__(self, url=None):
        self.engine = make_engine(url)
        Base.metadata.create_all(self.engine)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False)
    def put(self, id, kind, data, task_id='', scope='default'):
        with self.sessions.begin() as s:
            r = s.get(Record, id)
            if r:
                if r.kind != kind or r.scope != scope: raise ValueError('record identity conflict')
                r.data = json.dumps(data, default=str)
            else: s.add(Record(id=id, kind=kind, task_id=task_id, scope=scope, data=json.dumps(data, default=str)))
    def get(self, id, scope='default'):
        with self.sessions() as s:
            r = s.get(Record, id)
            return json.loads(r.data) if r and r.scope == scope else None
    def list(self, kind, task_id=None, scope='default', limit=100):
        with self.sessions() as s:
            q = s.query(Record).filter_by(kind=kind, scope=scope)
            if task_id is not None: q = q.filter_by(task_id=task_id)
            return [json.loads(r.data) for r in q.order_by(Record.created_at.desc()).limit(limit).all()]
    def recover(self):
        with self.sessions.begin() as s:
            for r in s.query(Record).filter_by(kind='task').all():
                data = json.loads(r.data)
                if data.get('status') in ('queued','running'):
                    data.update(status='interrupted', error='Process restarted before completion; submit a new task to retry.')
                    r.data = json.dumps(data)
