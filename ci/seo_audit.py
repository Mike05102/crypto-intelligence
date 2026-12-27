"""Check metadata and HTML discovery for the generated public pages."""
import argparse
import json
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit

from ci.site import PRODUCTION_ORIGIN


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.language = ''
        self.title = ''
        self.description = ''
        self.h1 = []
        self.canonical = []
        self.alternates = {}
        self.links = []
        self.schema = []
        self.robots = ''
        self.capture = ''
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'html':
            self.language = attrs.get('lang', '')
        elif tag == 'title':
            self.capture = 'title'
        elif tag == 'h1':
            self.h1.append('')
            self.capture = 'h1'
        elif tag == 'meta':
            if attrs.get('name') == 'description':
                self.description = attrs.get('content', '')
            if attrs.get('name') == 'robots':
                self.robots = attrs.get('content', '')
        elif tag == 'link':
            if attrs.get('rel') == 'canonical':
                self.canonical.append(attrs.get('href'))
            if attrs.get('rel') == 'alternate' and 'hreflang' in attrs:
                self.alternates[attrs['hreflang']] = attrs.get('href')
        elif tag == 'a' and attrs.get('href') and 'nofollow' not in (attrs.get('rel') or '').split():
            self.links.append(attrs['href'])
        elif tag == 'script' and attrs.get('type') == 'application/ld+json':
            self.capture = 'schema'

    def handle_endtag(self, tag):
        if tag in ('title', 'h1', 'script'):
            self.capture = ''

    def handle_data(self, text):
        if self.capture == 'h1':
            self.h1[-1] += text
        elif self.capture == 'title':
            self.title += text
        elif self.capture == 'schema':
            self.schema.append(json.loads(text))


def audit(output, origin=PRODUCTION_ORIGIN):
    urls = (output / 'sitemap.txt').read_text(encoding='utf-8').splitlines()
    if not urls or len(urls) != len(set(urls)) or any(not url.startswith(origin + '/') for url in urls):
        raise ValueError('Invalid public route inventory')
    pages = {}
    for url in urls:
        route = urlsplit(url).path
        page = Page((output / route.lstrip('/') / 'index.html').read_text(encoding='utf-8'))
        pages[url] = page
    titles = Counter(page.title for page in pages.values())
    descriptions = Counter(page.description for page in pages.values())
    errors = {}
    rows = []
    incoming = Counter()
    graph = {url:set() for url in urls}
    for url, page in pages.items():
        route = urlsplit(url).path
        ja = not route.startswith('/en/')
        expected = {'ja': origin + (route if ja else route[3:]),
                    'en': origin + ('/en' + route if ja else route)}
        expected['x-default'] = expected['ja']
        issues = []
        if page.language != ('ja' if ja else 'en') or page.canonical != [url] or page.alternates != expected:
            issues.append('language, canonical or reciprocal alternate')
        if not set(expected.values()) <= pages.keys():
            issues.append('missing alternate page')
        if not page.title.strip() or titles[page.title] != 1 or not page.description.strip():
            issues.append('missing metadata or duplicate title')
        if not any(text.strip() for text in page.h1) or not page.schema or 'noindex' in page.robots.lower():
            issues.append('heading, structured data or indexing')
        for link in page.links:
            target = urlsplit(urljoin(url, link))
            if target.scheme + '://' + target.netloc == origin:
                address = origin + target.path
                query=parse_qs(target.query)
                if target.path in ('/','/en/') and ('lang' in query or 'rankings' in query.get('view',[])):
                    issues.append('internal link to deprecated home query alias')
                if address in pages and address != url:
                    incoming[address] += 1
                    graph[url].add(address)
        if issues:
            errors[url] = issues
        rows.append({'url': url, 'title': page.title, 'description': page.description,
                     'headings': [heading.strip() for heading in page.h1 if heading.strip()]})
    for url in pages.keys() - incoming.keys():
        errors.setdefault(url, []).append('no internal link from a public page')
    # A link between two unreachable pages is not crawler discovery.
    # Prove the canonical inventory is traversable from the language homepages.
    reached=set()
    frontier=[origin+'/',origin+'/en/']
    while frontier:
        url=frontier.pop()
        if url in reached or url not in graph:continue
        reached.add(url)
        frontier.extend(graph[url]-reached)
    for url in pages.keys()-reached:
        errors.setdefault(url,[]).append('not reachable from a canonical language homepage')

    return {'count': len(pages), 'reachable_count':len(reached),'errors': errors, 'duplicate_description_pages':
            sum(count for count in descriptions.values() if count > 1), 'pages': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dist', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = audit(args.dist)
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'{result["count"]} public pages; {result["reachable_count"]} reachable from canonical homes; duplicate descriptions: {result["duplicate_description_pages"]}')
    if result['errors']:
        print(json.dumps(result['errors'], ensure_ascii=False, indent=2))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
