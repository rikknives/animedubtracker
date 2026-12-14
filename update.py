"""Build docs/data.json from the MyAnimeList English dub forum thread."""
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

SOURCE = 'https://myanimelist.net/forum/?topicid=1692966'
ANILIST = 'https://graphql.anilist.co'
OUT = Path(__file__).parent / 'docs' / 'data.json'
DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
DATE = r'(?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4}'
MEDIA = 'idMal averageScore coverImage{large} title{romaji english} synonyms'


def classify(heading):
    """Map a heading in the post to (tab, group, meaning of a trailing *)."""
    name = re.sub(r'\s*-\s*\d+$', '', heading)
    if name.startswith('Currently Streaming'):
        return 'airing', None, None
    if name.startswith('Upcoming SimulDubbed'):
        return 'upcoming', name.split(' for ')[-1], 'Not confirmed'
    if name.startswith('Upcoming Dubbed'):
        return 'upcoming', 'Movies and releases', 'Theatrical release'
    if name.startswith('Announced'):
        return 'upcoming', 'Announced, no date yet', 'Theatrical run only so far'
    if name.startswith('Released Dubbed Anime Awaiting'):
        return 'released', 'Awaiting streaming', 'Not confirmed'
    if name.startswith('Released Dubbed'):
        return 'released', 'Released', 'Not confirmed'
    if name.startswith('Finished'):
        return 'finished', None, 'Not confirmed'
    return None


def own_text(li):
    """Text and first link of one list entry. The post never closes its <li> tags."""
    parts, link = [], None
    for child in li.children:
        name = getattr(child, 'name', None)
        if name in ('li', 'ul') or (name == 'br' and parts):
            break
        if name == 'a' and link is None:
            link = child.get('href')
        parts.append(child.get_text() if name else str(child))
    return ' '.join(''.join(parts).split()), link


def parse(html):
    post = BeautifulSoup(html, 'html.parser').select_one('[id^="message"] td')
    if post is None:
        raise ValueError('forum post not found')
    items, current, day, updated = [], None, None, None
    for node in post.descendants:
        name = getattr(node, 'name', None)
        if name == 'b':
            heading = ' '.join(node.get_text(' ').split())
            if re.fullmatch(DATE, heading):
                updated = heading
            elif heading.startswith('SIDE NOTE'):
                current = None
            elif heading != 'NOTE':
                current = classify(heading)
            continue
        if name != 'li' or current is None:
            continue
        section, group, star = current
        text, link = own_text(node)
        if text in DAYS:
            day = text
            continue
        if not text:
            continue
        item = {'section': section}
        if group:
            item['group'] = group
        if section == 'airing':
            item['day'] = day
            if '**' in text:
                item['note'] = 'Dub paused'
            text = text.replace('**', '').strip()
        elif text.endswith('*'):
            item['note'] = star
            text = text.rstrip('* ')
        if section in ('released', 'finished'):
            studio = re.search(r'\s*\(([^()]+)\)$', text)
            if studio and not studio.group(1).startswith('Episode'):
                item['studio'] = studio.group(1)
                text = text[:studio.start()]
        date = re.search(rf'\s+-\s+({DATE})', text)
        if date:
            item['date'] = date.group(1)
            text = text[:date.start()]
        episodes = re.search(r'\(Episodes?:\s*([^)]*)\)', text)
        if episodes:
            if section == 'airing' and '/' in episodes.group(1):
                item['ep'], item['total'] = (p.strip() for p in episodes.group(1).split('/', 1))
            else:
                item['episodes'] = episodes.group(1)
            text = text[:episodes.start()]
        item['title'] = text.strip(' *')
        mal = re.match(r'https://myanimelist\.net/anime/(\d+)', link or '')
        if mal:
            item['id'] = int(mal.group(1))
            item['url'] = link
        items.append(item)
    return updated, items


def key(title):
    return re.sub(r'[^a-z0-9]', '', (title or '').lower())


def anilist(query, variables):
    for _ in range(3):
        response = requests.post(ANILIST, json={'query': query, 'variables': variables}, timeout=30)
        if response.status_code == 429:
            time.sleep(int(response.headers.get('Retry-After', 60)))
            continue
        # A search with no match answers 404 but still returns the other results.
        if response.status_code not in (200, 404):
            response.raise_for_status()
        return response.json().get('data') or {}
    raise requests.RequestException('AniList rate limit')


def apply(item, media):
    item['img'] = media['coverImage']['large']
    if media.get('averageScore'):
        item['score'] = media['averageScore'] / 10


def add_covers(items):
    """Look up covers by MAL id, then by exact title for entries without a link."""
    ids = sorted({i['id'] for i in items if 'id' in i})
    found = {}
    query = 'query($ids:[Int]){Page(perPage:50){media(idMal_in:$ids,type:ANIME){%s}}}' % MEDIA
    for start in range(0, len(ids), 50):
        for media in anilist(query, {'ids': ids[start:start + 50]})['Page']['media']:
            found[media['idMal']] = media
        time.sleep(2)
    for item in items:
        if item.get('id') in found:
            apply(item, found[item['id']])

    missing = [i for i in items if 'img' not in i]
    for start in range(0, len(missing), 8):
        batch = missing[start:start + 8]
        args = ','.join(f'$s{n}:String' for n in range(len(batch)))
        body = ' '.join(f'm{n}:Page(perPage:5){{media(search:$s{n},type:ANIME){{{MEDIA}}}}}' for n in range(len(batch)))
        data = anilist(f'query({args}){{{body}}}', {f's{n}': i['title'] for n, i in enumerate(batch)})
        for n, item in enumerate(batch):
            for media in (data.get(f'm{n}') or {}).get('media', []):
                names = [*media['title'].values(), *media['synonyms']]
                # Only an exact title match, so a card never shows another show's art.
                if key(item['title']) in map(key, names):
                    apply(item, media)
                    break
        time.sleep(2)


def add_mal_covers(items, limit=80):
    """Fallback: read the cover from the anime's own MyAnimeList page."""
    linked = [i for i in items if 'img' not in i and 'id' in i]
    for item in linked[:limit]:
        response = requests.get(f"https://myanimelist.net/anime/{item['id']}", timeout=30)
        if response.status_code in (403, 429):
            break  # Being blocked: stop, the next run tries again.
        if response.ok:
            page = BeautifulSoup(response.text, 'html.parser')
            tag = page.select_one('meta[property="og:image"]')
            image = tag.get('content', '') if tag else ''
            if image.startswith('https://cdn.myanimelist.net/images/anime/'):
                item['img'] = image
                score = page.select_one('[itemprop="ratingValue"]')
                if score and re.fullmatch(r'\d+\.\d+', score.get_text(strip=True)):
                    item['score'] = round(float(score.get_text(strip=True)), 1)
        time.sleep(1)


def main():
    response = requests.get(SOURCE, timeout=30)
    response.raise_for_status()
    updated, items = parse(response.text)
    if not any(i['section'] == 'airing' for i in items):
        sys.exit('No airing anime found; keeping the existing data.')

    old = json.loads(OUT.read_text(encoding='utf-8')) if OUT.exists() else {}
    cache = {i['title']: i for i in old.get('items', []) if 'img' in i}
    for item in items:
        previous = cache.get(item['title'])
        if previous and previous.get('id') == item.get('id'):
            item['img'] = previous['img']
            if 'score' in previous:
                item['score'] = previous['score']
    # Two sources, so one being down does not leave the cards empty.
    for lookup in (add_covers, add_mal_covers):
        try:
            lookup([i for i in items if 'img' not in i])
        except (requests.RequestException, ValueError, KeyError) as error:
            print(f'{lookup.__name__} failed: {error}')

    data = {'updated': updated, 'items': items}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    for section in ('airing', 'upcoming', 'released', 'finished'):
        group = [i for i in items if i['section'] == section]
        print(f"{section}: {len(group)} ({sum('img' in i for i in group)} with covers)")


if __name__ == '__main__':
    main()
