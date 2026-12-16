import argparse
from contextlib import closing
import json
from .settings import load
from .storage.archive import Archive
from .agent.runner import investigate
from .values import encode
from .adapters import LocalAI
from .corpus import ExistingCorpus


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['study','ask','history','serve'])
    parser.add_argument('value', nargs='?')
    parser.add_argument('--dialog', default='default')
    args = parser.parse_args()
    cfg = load()
    ai = LocalAI(cfg['local'], practice=cfg.get('llm5'))
    corpus = ExistingCorpus(cfg["corpus"], ai) if cfg.get('corpus',{}).get('enabled') else None
    store = Archive(cfg['local']['archive'])
    with closing(store.db):
        if args.action == 'study':
            if not args.value:
                parser.error('Укажите JSONL с фрагментами')
            with open(args.value, encoding='utf-8-sig') as stream:
                for line in stream:
                    if line.strip():
                        print(store.study(json.loads(line),ai))
        elif args.action == 'history':
            print(encode(store.history(args.dialog)))
        elif args.action == 'ask':
            print(encode(investigate(store, ai, args.value or '', args.dialog, corpus)))
        else:
            from .web import serve
            serve(store, ai, corpus, cfg.get('corpus',{}).get('allow_import',False))


if __name__ == '__main__':
    main()
