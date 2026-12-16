"""Адаптер старого config.toml без копирования реквизитов в репозиторий."""
from pathlib import Path
import tomllib


def read(path):
    return tomllib.loads(Path(path).read_text(encoding='utf-8-sig'))


def load(path='config.toml'):
    cfg = read(path)
    if 'memory' in cfg or cfg.get('legacy_file'):
        source = cfg if 'memory' in cfg else read(Path(path).parent / cfg['legacy_file'])
        inherited = convert(source)
        for section in ('local','corpus'):
            inherited[section].update(cfg.get(section,{}))
        if "llm5" in cfg or "llm5" in source:
            inherited["llm5"] = {**source.get("llm5", {}), **cfg.get("llm5", {})}
        return inherited
    return cfg


def convert(old):
    memory = old['memory']
    llm = old['llm4']
    base = llm['base_url'].rstrip('/')
    chat = base if base.endswith('/chat/completions') else base+'/chat/completions'
    return dict(local=dict(model=llm['model'],chat_url=chat,archive='research.sqlite',
                           embedding_url='http://127.0.0.1:8001/embed',
                           embedding_model='nomic-embed-text-v1.5'),
                corpus=dict(enabled=True,allow_import=False,postgres=memory['embedding_db_url'],
                            uri=memory['neo4j_uri'],database=memory['gk_database'],
                            user=memory['neo4j_user'],password=memory['neo4j_password']))
