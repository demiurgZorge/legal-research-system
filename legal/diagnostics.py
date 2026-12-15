"""Только агрегаты индекса, без текстов дел, векторов и строки подключения."""

TABLES = {
    'concepts': ('legal_concept_embeddings', 'code_id'),
    'summaries': ('legal_normative_summary_embeddings', 'source_id'),
}


def inspect_index(index, kind, codes, dimension=None):
    if kind not in TABLES:
        raise ValueError('Неизвестный индекс')
    table, column = TABLES[kind]
    meta = index.rows("""SELECT current_database() AS db, n.nspname AS schema
        FROM (SELECT to_regclass(%s) AS relation) t
        LEFT JOIN pg_class c ON c.oid=t.relation
        LEFT JOIN pg_namespace n ON n.oid=c.relnamespace""", table)[0]
    rows = []
    if meta['schema']:
        rows = index.rows(f"""SELECT {column} AS code, embedding_model AS model,
            vector_dims(embedding) AS dim, count(*) AS n FROM {table}
            GROUP BY 1,2,3 ORDER BY 1,2,3""")
    report = summarize(rows, codes, index.ai.space, dimension)
    if not meta['schema']:
        report['message'] = 'Таблица не видна в текущей базе и пути поиска схем.'
    if kind == 'concepts' and not rows:
        if index.rows("SELECT to_regclass('gk_concepts') AS old")[0]['old']:
            report['legacy_count'] = index.rows('SELECT count(*) AS n FROM gk_concepts')[0]['n']
    return dict(**meta, table=table, **report)


def summarize(rows, codes, model, dimension):
    scoped = [r for r in rows if r['code'] in codes]
    matching = [r for r in scoped if r['model'] == model]
    def count(items):
        return sum(r['n'] for r in items)
    if not rows:
        message = 'Таблица пуста. Проверьте базу и схему PostgreSQL.'
    elif not scoped:
        message = 'Нет записей для выбранных кодексов. Сверьте идентификаторы кодексов.'
    elif not matching:
        message = ('Фильтр embedding_model исключил все строки. Если векторы созданы той же моделью, '
                   'укажите её метку из таблицы в [local] embedding_model и перезапустите сервер.')
    elif dimension is not None and any(r['dim'] != dimension for r in matching):
        message = 'Размерность индекса отличается от ответа сервиса. Проверьте выбор модели.'
    else:
        message = 'Есть строки с подходящей меткой модели и кодексом.'
    return dict(groups=rows, configured=model, total=count(rows), scoped=count(scoped),
                matching=count(matching), message=message, dimension=dimension)
