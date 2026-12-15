"""Publication checks: no-JS content, discoverability, links and safe rendering."""
import copy
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from urllib.parse import unquote, urljoin, urlparse
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('static_site', ROOT / 'scripts/static_site.py')
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.tags, self.text, self.scripts = [], [], []
        self.active_script = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if tag == 'script':
            self.active_script = {'attrs': attrs, 'text': ''}
            self.scripts.append(self.active_script)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.active_script = None

    def handle_data(self, data):
        if self.active_script is not None:
            self.active_script['text'] += data
        else:
            self.text.append(data)

    def select(self, tag, **attrs):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())]

    def alternates(self):
        return {a['hreflang']: a['href'] for a in self.select('link', rel='alternate')}


class StaticSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = json.loads((ROOT / 'docs/data/papers.json').read_text())
        cls.topics = json.loads((ROOT / 'data/topics.json').read_text())
        cls.config = json.loads((ROOT / 'data/site.json').read_text())
        cls.template = (ROOT / 'scripts/templates/atlas.html').read_text()
        cls.outputs = site.render_site(cls.payload, cls.topics, cls.config, cls.template)
        cls.pages = {path: Page(content) for path, content in cls.outputs.items() if path.endswith('.html')}

    def test_every_guide_is_complete_without_javascript(self):
        for lang in ('en', 'zh'):
            library = self.pages[f'{lang}/index.html']
            library_links = {a['href'] for a in library.select('a')}
            for paper in self.payload['papers']:
                with self.subTest(lang=lang, paper=paper['id']):
                    path = site.paper_path(lang, paper['id'])
                    self.assertIn(f'papers/{paper["id"]}/', library_links)
                    page = self.pages[path]
                    self.assertEqual(page.select('html')[0]['lang'], 'en' if lang == 'en' else 'zh-CN')
                    self.assertEqual(len(page.select('h1')), 1)
                    text = '\n'.join(page.text)
                    self.assertIn(paper['title'], text)
                    self.assertIn(paper[lang]['problem'], text)
                    for value in paper['reading']['guide'][lang].values():
                        for paragraph in value if isinstance(value, list) else [value]:
                            self.assertIn(paragraph, text)
                    self.assertIn(paper['reading']['fullText'], {a['href'] for a in page.select('a')})
            for topic in self.topics:
                self.assertIn(f'topics/{topic["slug"]}/', library_links)
        for path, page in self.pages.items():
            if path != 'index.html':
                self.assertEqual([s['attrs'].get('type') for s in page.scripts], ['application/ld+json'])

    def test_canonical_metadata_and_language_links_are_consistent(self):
        titles = set()
        for path, page in self.pages.items():
            with self.subTest(path=path):
                canonical = page.select('link', rel='canonical')
                self.assertEqual(canonical, [{'rel': 'canonical', 'href': site.absolute(self.config, path)}])
                self.assertTrue(page.select('meta', name='description')[0]['content'])
                self.assertEqual(page.select('meta', property='og:url')[0]['content'], canonical[0]['href'])
                graph = json.loads(page.scripts[0]['text'])['@graph']
                self.assertEqual(graph[0]['name'], 'Awesome-Science-Agents contributors')
                self.assertEqual(graph[-1]['url'], canonical[0]['href'])
                if '/papers/' in path or '/topics/' in path:
                    self.assertEqual(graph[-1]['@type'], 'Article')
                    self.assertEqual(graph[-1]['author'], {'@id': graph[0]['@id']})
                    self.assertTrue(graph[-1]['citation'])
                self.assertNotIn(graph[-1]['name'], titles)
                titles.add(graph[-1]['name'])
                if path != 'index.html':
                    expected = {lang: site.absolute(self.config, lang + path[2:]) for lang in ('en', 'zh')}
                    expected['x-default'] = expected['en']
                    self.assertEqual(page.alternates(), expected)
                    opposite = ('zh' if path.startswith('en/') else 'en') + path[2:]
                    self.assertEqual(self.pages[opposite].alternates(), expected)

    def test_sitemap_matches_all_canonical_pages(self):
        ns = {'s': 'http://www.sitemaps.org/schemas/sitemap/0.9', 'x': 'http://www.w3.org/1999/xhtml'}
        root = ET.fromstring(self.outputs['sitemap.xml'])
        urls = root.findall('s:url', ns)
        self.assertEqual(len(urls), 1 + 2 * (1 + len(self.payload['papers']) + len(self.topics)))
        by_url = {site.absolute(self.config, p): page for p, page in self.pages.items()}
        self.assertEqual({u.findtext('s:loc', namespaces=ns) for u in urls}, set(by_url))
        for item in urls:
            url = item.findtext('s:loc', namespaces=ns)
            self.assertFalse(urlparse(url).query)
            self.assertRegex(item.findtext('s:lastmod', namespaces=ns), r'^\d{4}-\d{2}-\d{2}$')
            self.assertEqual({a.attrib['hreflang']: a.attrib['href'] for a in item.findall('x:link', ns)}, by_url[url].alternates())

    def test_all_local_links_assets_and_fragments_resolve_under_prefix(self):
        base = urlparse(self.config['baseUrl'])
        for path, page in self.pages.items():
            for tag, attrs in page.tags:
                for attr in ('href', 'src'):
                    value = attrs.get(attr)
                    if not value:
                        continue
                    target = urlparse(urljoin(site.absolute(self.config, path), value))
                    if target.netloc != base.netloc:
                        continue
                    with self.subTest(path=path, target=value):
                        self.assertTrue(target.path.startswith(base.path))
                        local = unquote(target.path[len(base.path):])
                        if not local or local.endswith('/'):
                            local += 'index.html'
                        self.assertTrue(local in self.outputs or (ROOT / 'docs' / local).is_file(), local)
                        if target.fragment and local in self.pages:
                            self.assertIn(unquote(target.fragment), {a.get('id') for _, a in self.pages[local].tags})

    def test_markup_in_editorial_text_cannot_create_executable_html(self):
        malicious = '</script><script>alert("unsafe")</script><img src=x onerror=alert(1)>'
        topics = copy.deepcopy(self.topics)
        topics[0]['en']['title'] = topics[0]['en']['answer'] = malicious
        result = site.render_site(self.payload, topics, self.config, self.template)
        page = Page(result[site.topic_path('en', topics[0]['slug'])])
        self.assertEqual(len(page.scripts), 1)
        self.assertFalse(page.select('img'))
        self.assertIn(malicious, '\n'.join(page.text))
        self.assertEqual(json.loads(page.scripts[0]['text'])['@graph'][-1]['name'], malicious)

    def test_invalid_topics_and_missing_template_markers_fail(self):
        for key, value in [('slug', '../escape'), ('reviewed', ''), ('rows', [{'paper': 'missing'}]),
                           ('sources', [{'url': 'javascript:alert(1)'}]), ('sources', [{'url': 'https:missing-host'}])]:
            with self.subTest(key=key, value=value):
                topics = copy.deepcopy(self.topics)
                topics[0][key] = value
                with self.assertRaises(ValueError):
                    site.render_site(self.payload, topics, self.config, self.template)
        with self.assertRaisesRegex(ValueError, 'METADATA marker'):
            site.render_site(self.payload, self.topics, self.config, self.template.replace('<!-- STATIC:METADATA -->', ''))

    def test_stale_pages_and_removed_entries_are_handled_without_removing_unowned_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            site.sync_outputs(root, self.outputs)
            site.sync_outputs(root, self.outputs, check=True)
            path = site.paper_path('en', self.payload['papers'][0]['id'])
            (root / path).write_text('stale')
            with self.assertRaises(ValueError):
                site.sync_outputs(root, self.outputs, check=True)
            site.sync_outputs(root, self.outputs)
            (root / path).unlink()
            with self.assertRaises(ValueError):
                site.sync_outputs(root, self.outputs, check=True)
            site.sync_outputs(root, self.outputs)
            (root / 'manual.html').write_text('maintained separately')
            reduced = {p: c for p, c in self.outputs.items() if p != path}
            with self.assertRaises(ValueError):
                site.sync_outputs(root, reduced, check=True)
            site.sync_outputs(root, reduced)
            self.assertFalse((root / path).exists())
            self.assertEqual((root / 'manual.html').read_text(), 'maintained separately')
            manifest = root / '.generated-pages.json'
            manifest.write_text(json.dumps([*reduced, 'manual.html']))
            with self.assertRaisesRegex(ValueError, 'unexpected generated path'):
                site.sync_outputs(root, reduced)
            self.assertTrue((root / 'manual.html').exists())

    def test_fork_base_url_updates_metadata_without_breaking_relative_navigation(self):
        config = {**self.config, 'baseUrl': 'https://example.org/a/fork/'}
        result = site.render_site(self.payload, self.topics, config, self.template)
        path = site.topic_path('zh', self.topics[0]['slug'])
        page = Page(result[path])
        self.assertEqual(page.select('link', rel='canonical')[0]['href'], 'https://example.org/a/fork/' + path.removesuffix('index.html'))
        self.assertEqual(page.select('a'), self.pages[path].select('a'))


if __name__ == '__main__':
    unittest.main()
