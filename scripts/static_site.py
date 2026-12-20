"""Render crawlable reading guides from the same reviewed data as the atlas."""
import html
import json
import posixpath
import re
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree as ET

LANGUAGES = ('en', 'zh')
LABELS = {
    'en': {
        'library': 'Reading library', 'atlas': 'Interactive atlas', 'topics': 'Research guides',
        'guide': 'PAPER & SOFTWARE NOTES', 'question': 'What problem does it address?',
        'method': 'Approach', 'evaluation': 'Evidence at a glance', 'context': 'Research setting',
        'steps': 'Method and analysis', 'evidence': 'Evidence and interpretation',
        'visual': 'Reading the figures and tables', 'caveat': 'Limitations',
        'takeaways': 'Key takeaways', 'sources': 'Sources and attribution',
        'figures': 'Selected source figures', 'tables': 'Selected source tables',
        'original': 'Original source', 'code': 'Code', 'reviewed': 'Sources checked',
        'date': 'Catalog month', 'authors': 'Original work authors',
        'institution': 'Institutions listed in the source', 'unknown': 'Not explicitly stated',
        'partial': 'Partially identified', 'related': 'Continue reading',
        'editorial': 'Editorial reading guide by Awesome-Science-Agents contributors. This is a guide to the linked work, not the original paper or an independent replication.',
        'collection': 'AI agents for scientific discovery: papers, tools and benchmarks',
        'intro': 'Browse {count} papers and research tools, with bilingual explanations of methods, evidence and limitations. Each entry links to its original sources.',
        'compare': 'Comparison at a glance', 'selection': 'How to use this comparison',
        'skip': 'Skip to content', 'sourcefig': 'Figures and tables belong to their original authors or publishers. Captions below are editorial explanations.',
    },
    'zh': {
        'library': '完整导读目录', 'atlas': '交互图谱', 'topics': '研究专题',
        'guide': '论文与工具导读', 'question': '解决什么问题？',
        'method': '方法概览', 'evaluation': '证据概览', 'context': '具体研究场景',
        'steps': '方法与分析过程', 'evidence': '依据、结果与解读',
        'visual': '图表导读', 'caveat': '适用边界',
        'takeaways': '关键要点', 'sources': '来源与署名',
        'figures': '原文图像选读', 'tables': '原文结果表选读',
        'original': '原始来源', 'code': '代码', 'reviewed': '资料核对',
        'date': '文库标注月份', 'authors': '原始作品作者',
        'institution': '来源列明的机构', 'unknown': '公开资料未明确列出',
        'partial': '部分机构已确认', 'related': '继续阅读',
        'editorial': '本页由 Awesome-Science-Agents contributors 整理，是对所链接作品的编辑导读，并非原论文或独立复现实验。',
        'collection': '科学发现中的 AI 智能体：论文、工具与评测基准',
        'intro': '浏览 {count} 篇论文与研究工具，阅读方法、证据与适用边界的中英文解读。每篇导读均链接原始来源。',
        'compare': '对照速览', 'selection': '如何使用这份比较',
        'skip': '跳至正文', 'sourcefig': '图像与表格版权归原作者或出版方；下方说明为编辑解读。',
    },
}
DOMAINS = {
    'general': ('General science', '通用科学'), 'physical': ('Physical sciences', '物理与材料'),
    'life': ('Life sciences', '生命科学'), 'social': ('Social science & simulation', '社会与模拟'),
    'benchmark': ('Benchmarks & evaluation', '基准与评估'),
}


def esc(value):
    return html.escape(str(value), quote=True)


def relative(current, destination):
    """URLs remain valid under a GitHub Pages project prefix and on localhost."""
    result = posixpath.relpath(destination, posixpath.dirname(current) or '.')
    if result == 'index.html':
        return './'
    return result[:-10] if result.endswith('index.html') else result


def paper_path(lang, paper_id):
    return f'{lang}/papers/{paper_id}/index.html'


def topic_path(lang, slug):
    return f'{lang}/topics/{slug}/index.html'


def absolute(config, path):
    return urljoin(config['baseUrl'], path.removesuffix('index.html'))


def link(url, label, class_name=''):
    return f'<a href="{esc(url)}"' + (f' class="{esc(class_name)}"' if class_name else '') + f'>{esc(label)}</a>'


def paragraph(text):
    return f'<p>{esc(text)}</p>'


def section(section_id, title, content):
    return f'<section id="{esc(section_id)}"><h2>{esc(title)}</h2>{content}</section>'


def validate_inputs(payload, topics, config):
    parsed = urlparse(config['baseUrl'])
    if parsed.scheme != 'https' or not parsed.netloc or parsed.query or parsed.fragment or not parsed.path.endswith('/'):
        raise ValueError('baseUrl must be an absolute HTTPS directory URL')
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', config['published']):
        raise ValueError('Missing static-site publication date')
    ids = {p['id'] for p in payload['papers']}
    slugs = set()
    for topic in topics:
        slug = topic['slug']
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', slug) or slug in slugs:
            raise ValueError('Invalid or duplicate topic slug')
        slugs.add(slug)
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', topic['reviewed']):
            raise ValueError('Missing topic review date')
        if not topic['rows'] or any(row['paper'] not in ids for row in topic['rows']):
            raise ValueError('Topic references an unknown paper')
        for source in topic['sources']:
            parsed_source = urlparse(source['url'])
            if parsed_source.scheme not in ('https', 'http') or not parsed_source.netloc:
                raise ValueError('Invalid topic source URL')
        for lang in LANGUAGES:
            edition = topic[lang]
            if any(not isinstance(edition.get(k), str) or not edition[k].strip()
                   for k in ('title', 'description', 'answer', 'selection')):
                raise ValueError('Incomplete bilingual topic')
            if len(edition['columns']) != 3 or not edition['questions']:
                raise ValueError('Incomplete topic comparison')
            for row in topic['rows']:
                if len(row.get(lang, [])) != 2 or not all(row[lang]):
                    raise ValueError('Incomplete bilingual topic row')
            for question in edition['questions']:
                if not question.get('question') or not question.get('answer'):
                    raise ValueError('Incomplete topic question')


def metadata(config, path, lang, title, description, counterparts, modified, page_type, citations=()):
    url = absolute(config, path)
    publisher = {'@type': 'Organization', '@id': config['baseUrl'] + '#contributors',
                 'name': config['publisher'], 'url': config['repository']}
    website = {'@type': 'WebSite', '@id': config['baseUrl'] + '#website',
               'name': config['name'], 'url': config['baseUrl'], 'inLanguage': list(LANGUAGES),
               'publisher': {'@id': publisher['@id']}}
    page = {'@type': page_type, '@id': url + '#page', 'url': url, 'name': title,
            'description': description, 'inLanguage': 'zh-CN' if lang == 'zh' else 'en',
            'dateModified': modified, 'isPartOf': {'@id': website['@id']},
            'publisher': {'@id': publisher['@id']}}
    if page_type == 'Article':
        page.update(headline=title, author={'@id': publisher['@id']},
                    datePublished=config['published'], mainEntityOfPage=url, citation=list(citations))
    graph = {'@context': 'https://schema.org', '@graph': [publisher, website, page]}
    serialized = json.dumps(graph, ensure_ascii=False).replace('<', r'\u003c')
    tags = [
        f'<title>{esc(title)} | {esc(config["name"])}</title>',
        f'<meta name="description" content="{esc(description)}">',
        f'<link rel="canonical" href="{esc(url)}">',
        f'<meta property="og:type" content="{"article" if page_type == "Article" else "website"}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(description)}">',
        f'<meta property="og:url" content="{esc(url)}">',
        f'<meta property="og:site_name" content="{esc(config["name"])}">',
        f'<meta property="og:locale" content="{"zh_CN" if lang == "zh" else "en_US"}">',
        f'<meta property="og:image" content="{esc(absolute(config, "assets/atlas-preview.png"))}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(title)}">',
        f'<meta name="twitter:description" content="{esc(description)}">',
        f'<meta name="twitter:image" content="{esc(absolute(config, "assets/atlas-preview.png"))}">',
    ]
    for code, counterpart in counterparts.items():
        tags.append(f'<link rel="alternate" hreflang="{code}" href="{esc(absolute(config, counterpart))}">')
    if counterparts:
        tags.append(f'<link rel="alternate" hreflang="x-default" href="{esc(absolute(config, counterparts["en"]))}">')
    tags.append(f'<script type="application/ld+json">{serialized}</script>')
    return '\n'.join(tags)


def shell(config, path, lang, title, description, counterparts, modified, page_type, body, citations=()):
    w = LABELS[lang]
    language_links = []
    for code in LANGUAGES:
        current = ' aria-current="page"' if code == lang else ''
        language_links.append(f'<a href="{esc(relative(path, counterparts[code]))}" lang="{code}" hreflang="{code}"{current}>{"EN" if code == "en" else "中文"}</a>')
    languages = ' '.join(language_links)
    nav = ' '.join([
        link(relative(path, f'{lang}/index.html'), w['library']),
        link(relative(path, 'index.html') + f'?lang={lang}', w['atlas']),
        link(config['repository'], 'GitHub'),
    ])
    return f'''<!doctype html>
<html lang="{'zh-CN' if lang == 'zh' else 'en'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#126c54">
{metadata(config, path, lang, title, description, counterparts, modified, page_type, citations)}
<link rel="icon" href="{esc(relative(path, 'assets/favicon.svg'))}" type="image/svg+xml">
<link rel="stylesheet" href="{esc(relative(path, 'assets/guide.css'))}">
</head>
<body>
<a class="skip-link" href="#main">{w['skip']}</a>
<header class="site-header"><a class="brand" href="{esc(relative(path, 'index.html'))}">SCIENCE AGENT <strong>ATLAS</strong></a><nav aria-label="Navigation">{nav}</nav><nav class="languages" aria-label="Language">{languages}</nav></header>
<main id="main">{body}</main>
<footer><strong>{esc(config['publisher'])}</strong><p>{w['editorial']}</p>{link(config['repository'] + '#citation', 'Citation')} · {link(relative(path, 'sitemap.xml'), 'Sitemap')} · {link(config['repository'] + '/blob/main/LICENSE', 'License')}</footer>
</body>
</html>
'''


def render_paper(config, paper, lang, topics, papers):
    path = paper_path(lang, paper['id'])
    w, r, note = LABELS[lang], paper['reading'], paper[lang]
    guide = r['guide'][lang]
    counterparts = {code: paper_path(code, paper['id']) for code in LANGUAGES}
    title = paper['name'] + ('：方法、证据与局限' if lang == 'zh' else ': methods, evidence and limitations')
    modified = max(config['published'], paper['reviewed'])
    original_links = ' · '.join(link(url, w['original'] if kind == 'paper' else w['code'] if kind == 'code' else kind)
                                for kind, url in paper['links'].items())
    body = f'<article><header class="page-hero"><p class="eyebrow">{w["guide"]}</p><h1>{esc(paper["name"])}</h1><p class="subtitle">{esc(paper["title"])}</p><p class="meta">{w["date"]}: {esc(paper["date"])} · {w["reviewed"]}: <time datetime="{paper["reviewed"]}">{paper["reviewed"]}</time></p><p class="source-links">{original_links}</p></header>'
    body += f'<div class="lead">{paragraph(note["problem"])}</div>'
    body += section('takeaways', w['takeaways'], '<ul>' + ''.join(f'<li>{esc(t)}</li>' for t in r['takeaways'][lang]) + '</ul>')
    body += section('overview', w['method'], paragraph(note['method']) + paragraph(note['evaluation']))
    for key in ('context', 'steps', 'evidence', 'visual'):
        content = '<ol>' + ''.join(f'<li>{esc(t)}</li>' for t in guide[key]) + '</ol>' if key == 'steps' else ''.join(paragraph(t) for t in (guide[key] if isinstance(guide[key], list) else [guide[key]]))
        body += section(key, w[key], content)
    if r['figures']:
        figures = paragraph(w['sourcefig'])
        for figure in r['figures']:
            images = ''
            for i, image in enumerate(figure['images']):
                src = relative(path, image) if image.startswith('assets/') else image
                width, height = figure['sizes'][i]
                images += f'<a href="{esc(src)}"><img src="{esc(src)}" width="{width}" height="{height}" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="{esc(paper["name"] + " — " + figure["label"] + " — " + figure[lang])}"></a>'
            figures += f'<figure>{images}<figcaption><strong>{esc(figure["label"])}</strong>{paragraph(figure[lang])}{link(figure["source"], w["original"])}</figcaption></figure>'
        body += section('figures', w['figures'], figures)
    if r['tables']:
        tables = ''
        for table in r['tables']:
            rows = ''
            for i, row in enumerate(table['grid']):
                tag = 'th' if i == 0 else 'td'
                cells = ''.join(f'<{tag} colspan="{cell["colspan"]}" rowspan="{cell["rowspan"]}"' + (' scope="col"' if i == 0 else '') + f'>{esc(cell["text"])}</{tag}>' for cell in row)
                rows += f'<tr>{cells}</tr>'
            tables += f'<div class="table-scroll" tabindex="0" role="region" aria-label="{esc(table["label"])}"><table><caption>{esc(table["label"])}</caption><tbody>{rows}</tbody></table></div>{paragraph(table[lang])}{link(table["source"], w["original"])}'
        body += section('tables', w['tables'], tables)
    body += section('limitations', w['caveat'], paragraph(guide['caveat']))
    institutions = ', '.join(r['institutions']) or w['unknown']
    if r['affiliationStatus'] == 'partial':
        institutions += f' ({w["partial"]})'
    sources = paragraph(w['editorial']) + paragraph(w['authors'] + ': ' + (', '.join(paper['authors']) or w['unknown']))
    sources += paragraph(w['institution'] + ': ' + institutions) + link(r['institutionSource'], w['original'])
    urls = list(dict.fromkeys([r['fullText'], *paper['sources']]))
    sources += '<ol class="source-list">' + ''.join(f'<li>{link(url, url)}</li>' for url in urls) + '</ol>'
    body += section('sources', w['sources'], sources)
    related = [link(relative(path, topic_path(lang, topic['slug'])), topic[lang]['title'])
               for topic in topics if paper['id'] in {row['paper'] for row in topic['rows']}]
    related += [link(relative(path, paper_path(lang, other['id'])), other['name'])
                for other in papers if other['id'] != paper['id'] and other['domain'] == paper['domain']][:3]
    body += section('related', w['related'], '<ul>' + ''.join(f'<li>{item}</li>' for item in related) + '</ul>') + '</article>'
    return shell(config, path, lang, title, note['problem'], counterparts, modified, 'Article', body, urls)


def render_topic(config, topic, lang, papers):
    path, w, edition = topic_path(lang, topic['slug']), LABELS[lang], topic[lang]
    counterparts = {code: topic_path(code, topic['slug']) for code in LANGUAGES}
    body = f'<article><header class="page-hero"><p class="eyebrow">{w["topics"]}</p><h1>{esc(edition["title"])}</h1><p class="subtitle">{esc(edition["description"])}</p><p class="meta">{w["reviewed"]}: <time datetime="{topic["reviewed"]}">{topic["reviewed"]}</time></p></header><div class="lead">{paragraph(edition["answer"])}</div>'
    rows = ''
    for row in topic['rows']:
        p = papers[row['paper']]
        first = link(relative(path, paper_path(lang, p['id'])), p['name'])
        primary = p['links'].get('paper') or p['links']['code']
        first += '<br><small>' + link(primary, w['original']) + '</small>'
        rows += '<tr><th scope="row">' + first + '</th>' + ''.join(f'<td>{esc(cell)}</td>' for cell in row[lang]) + '</tr>'
    table = '<div class="table-scroll" tabindex="0" role="region" aria-label="' + esc(w['compare']) + '"><table><caption>' + esc(w['compare']) + '</caption><thead><tr>' + ''.join(f'<th scope="col">{esc(c)}</th>' for c in edition['columns']) + '</tr></thead><tbody>' + rows + '</tbody></table></div>'
    body += section('comparison', w['compare'], table)
    body += section('selection', w['selection'], paragraph(edition['selection']))
    for i, question in enumerate(edition['questions']):
        body += section(f'question-{i + 1}', question['question'], paragraph(question['answer']))
    body += section('sources', w['sources'], paragraph(w['editorial']) + '<ol>' + ''.join(f'<li>{link(source["url"], source["label"])}</li>' for source in topic['sources']) + '</ol>')
    body += '</article>'
    return shell(config, path, lang, edition['title'], edition['description'], counterparts,
                 max(config['published'], topic['reviewed']), 'Article', body,
                 [source['url'] for source in topic['sources']])


def render_library(config, payload, topics, lang):
    path, w = f'{lang}/index.html', LABELS[lang]
    description = w['intro'].format(count=len(payload['papers']))
    body = f'<header class="page-hero"><p class="eyebrow">AWESOME-SCIENCE-AGENTS</p><h1>{w["collection"]}</h1><p class="subtitle">{esc(description)}</p></header>'
    cards = ''.join(f'<li>{link(relative(path, topic_path(lang, t["slug"])), t[lang]["title"])}{paragraph(t[lang]["description"])}</li>' for t in topics)
    body += section('topics', w['topics'], '<ul class="topic-cards">' + cards + '</ul>')
    nav = ' · '.join(link('#' + domain, labels[0 if lang == 'en' else 1]) for domain, labels in DOMAINS.items())
    body += f'<nav class="domain-nav" aria-label="{w["library"]}">{nav}</nav>'
    for domain, labels in DOMAINS.items():
        items = ''
        for p in sorted((p for p in payload['papers'] if p['domain'] == domain), key=lambda p: (p['date'], p['name']), reverse=True):
            items += f'<li><span class="meta">{esc(p["date"])}</span><h3>{link(relative(path, paper_path(lang, p["id"])), p["name"])}</h3>{paragraph(p[lang]["problem"])}</li>'
        body += section(domain, labels[0 if lang == 'en' else 1], '<ul class="entry-list">' + items + '</ul>')
    return shell(config, path, lang, w['collection'], description, {code: f'{code}/index.html' for code in LANGUAGES},
                 max(config['published'], payload['reviewed']), 'CollectionPage', body)


def render_site(payload, topics, config, atlas_template):
    validate_inputs(payload, topics, config)
    for marker in ('METADATA', 'DISCOVERY', 'REVIEWED', 'TOTAL', 'EVOLVING', 'YEARS'):
        if atlas_template.count(f'<!-- STATIC:{marker} -->') != 1:
            raise ValueError(f'Atlas template must contain exactly one {marker} marker')
    outputs, records = {}, []
    papers = {p['id']: p for p in payload['papers']}
    for lang in LANGUAGES:
        outputs[f'{lang}/index.html'] = render_library(config, payload, topics, lang)
        for paper in payload['papers']:
            outputs[paper_path(lang, paper['id'])] = render_paper(config, paper, lang, topics, payload['papers'])
        for topic in topics:
            outputs[topic_path(lang, topic['slug'])] = render_topic(config, topic, lang, papers)
    home_metadata = metadata(config, 'index.html', 'zh', 'AI agents for scientific discovery · 科学智能体图谱',
                             f'Explore {len(papers)} papers, tools and benchmarks with bilingual reading guides on AI agents for scientific discovery.',
                             {}, max(config['published'], payload['reviewed']), 'CollectionPage')
    discovery = '<section class="discovery-links" aria-label="Reading library and research guides"><h2>阅读导读与专题 / Reading library &amp; research guides</h2><p>' + link('zh/', '全部中文导读') + ' · ' + link('en/', 'All English reading guides') + '</p><ul>'
    for topic in topics:
        discovery += '<li>' + link(relative('index.html', topic_path('zh', topic['slug'])), topic['zh']['title']) + ' · ' + link(relative('index.html', topic_path('en', topic['slug'])), topic['en']['title']) + '</li>'
    discovery += '</ul></section>'
    outputs['index.html'] = atlas_template.replace('<!-- STATIC:METADATA -->', home_metadata).replace('<!-- STATIC:DISCOVERY -->', discovery)
    years = sorted(p['date'][:4] for p in payload['papers'])
    for key, value in {'REVIEWED': payload['reviewed'].replace('-', '.'), 'TOTAL': len(papers),
                       'EVOLVING': sum(bool(p.get('evolving')) for p in payload['papers']),
                       'YEARS': years[0] + '—' + years[-1]}.items():
        outputs['index.html'] = outputs['index.html'].replace(f'<!-- STATIC:{key} -->', esc(value))
    if '<!-- STATIC:' in outputs['index.html']:
        raise ValueError('Unexpanded atlas template marker')
    # Only canonical, complete pages belong in the sitemap; app filter URLs do not.
    for path in sorted(outputs):
        lang = path.split('/')[0]
        if path == 'index.html':
            records.append((path, max(config['published'], payload['reviewed']), {}))
        else:
            counterparts = {code: code + path[len(lang):] for code in LANGUAGES}
            if '/papers/' in path:
                modified = max(config['published'], papers[path.split('/')[2]]['reviewed'])
            elif '/topics/' in path:
                modified = max(config['published'], next(t['reviewed'] for t in topics if t['slug'] == path.split('/')[2]))
            else:
                modified = max(config['published'], payload['reviewed'])
            records.append((path, modified, counterparts))
    ns, xhtml = 'http://www.sitemaps.org/schemas/sitemap/0.9', 'http://www.w3.org/1999/xhtml'
    ET.register_namespace('', ns)
    ET.register_namespace('xhtml', xhtml)
    root = ET.Element(f'{{{ns}}}urlset')
    for path, modified, counterparts in records:
        item = ET.SubElement(root, f'{{{ns}}}url')
        ET.SubElement(item, f'{{{ns}}}loc').text = absolute(config, path)
        ET.SubElement(item, f'{{{ns}}}lastmod').text = modified
        for code, counterpart in counterparts.items():
            ET.SubElement(item, f'{{{xhtml}}}link', {'rel': 'alternate', 'hreflang': code, 'href': absolute(config, counterpart)})
        if counterparts:
            ET.SubElement(item, f'{{{xhtml}}}link', {'rel': 'alternate', 'hreflang': 'x-default', 'href': absolute(config, counterparts['en'])})
    ET.indent(root)
    outputs['sitemap.xml'] = '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding='unicode') + '\n'
    return outputs


def sync_outputs(directory, outputs, check=False):
    manifest = directory / '.generated-pages.json'
    previous = set(json.loads(manifest.read_text())) if manifest.exists() else set()
    current = set(outputs)
    manifest_text = json.dumps(sorted(current), indent=2) + '\n'
    stale = sorted(path for path, content in outputs.items() if not (directory / path).is_file() or (directory / path).read_text() != content)
    removed = previous - current
    if check:
        if stale or removed or not manifest.exists() or manifest.read_text() != manifest_text:
            raise ValueError(f'Static pages are stale. Run npm run build. Missing/changed: {stale[:5]}; obsolete: {sorted(removed)[:5]}')
        return
    for path in removed:
        # Only prune files owned by this generator, never arbitrary manifest paths.
        if not re.fullmatch(r'(en|zh)/(papers/p-[a-f0-9]{12}/|topics/[a-z0-9-]+/)?index.html', path):
            raise ValueError(f'Refusing to remove unexpected generated path: {path}')
        (directory / path).unlink(missing_ok=True)
    for path, content in outputs.items():
        target = directory / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    manifest.write_text(manifest_text)
