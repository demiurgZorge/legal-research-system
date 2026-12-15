import argparse
from contextlib import closing
import json
from pathlib import Path
import tomllib
from .core import Archive, investigate, encode
from .adapters import LocalAI, ExistingCorpus


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['study','ask','history','serve'])
    parser.add_argument('value', nargs='?')
    parser.add_argument('--dialog', default='default')
    args = parser.parse_args()
    cfg = tomllib.loads(Path('config.toml').read_text(encoding='utf-8-sig'))
    ai = LocalAI(cfg['local'])
    corpus = ExistingCorpus(cfg['corpus']) if cfg.get('corpus',{}).get('enabled') else None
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
            serve(store, ai, corpus)


if __name__ == '__main__':
    main()
