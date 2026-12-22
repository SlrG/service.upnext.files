"""Finds the episode after a given file by looking at names only.

`listdir(folder)` must return (folders, files), like xbmcvfs.listdir.
"""
import re
from collections import namedtuple

# strong: the name clearly says "episode". Weak numbers ("03 - Title") could be
# anything, so they only count if the next file is exactly one higher.
Episode = namedtuple('Episode', 'show season first last title strong')

STRONG = (
    re.compile(r'(?<![a-z0-9])s(?P<s>\d{1,4})[ ._-]*e(?P<e>\d{1,4})'
               r'(?:(?:[ ._]?-[ ._]?e?|e)(?P<l>\d{1,4})(?![a-z0-9]))?(?!\d)', re.I),
    re.compile(r'(?<![a-z0-9])(?P<s>\d{1,2})x(?P<e>\d{2,3})(?!\d)', re.I),
    re.compile(r'(?<![a-z0-9])(?:staffel|season)[ ._-]*(?P<s>\d{1,2})[ ._,-]*'
               r'(?:folge|episode|ep)[ ._-]*(?P<e>\d{1,4})(?!\d)', re.I),
    re.compile(r'(?<![a-z0-9])(?:folge|episode|ep|e)[ ._-]*(?P<e>\d{1,4})(?!\d)', re.I),
)
WEAK = re.compile(r'^(?P<e>\d{1,3})(?=$|[ ._-])')
SEASON_FOLDER = re.compile(r'(?<![a-z0-9])(?:staffel|season|s)[ ._-]*(\d{1,4})(?![a-z0-9])', re.I)
JUNK = re.compile(r'(?:^|[ ._-])(?:sample|trailer)(?:$|[ ._-])', re.I)


def split(path):
    """'smb://nas/tv/a.mkv' -> ('smb://nas/tv/', 'a.mkv')"""
    cut = max(path.rfind('/'), path.rfind('\\')) + 1
    return path[:cut], path[cut:]


def stem(name):
    return name.rsplit('.', 1)[0] if '.' in name else name


def normal(text):
    return re.sub(r'[\W_]+', ' ', text.casefold()).strip()


def natural(name):
    return [(0, int(part), '') if part.isdigit() else (1, 0, part)
            for part in re.split(r'(\d+)', name.casefold()) if part]


def season_of(folder_name):
    match = SEASON_FOLDER.search(folder_name)
    return int(match.group(1)) if match else None


def parse(name):
    """Read show, season and episode from a name without extension"""
    for pattern in STRONG:
        match = pattern.search(name)
        if match:
            groups = match.groupdict()
            first = int(groups['e'])
            last = int(groups.get('l') or first)
            title = name[match.end():]
            if not first < last <= first + 5:
                # "S01E01 - 24 Hours": the number belongs to the title
                last = first
                title = name[match.end('e'):]
            return Episode(normal(name[:match.start()]),
                           int(groups['s']) if groups.get('s') else None,
                           first, last,
                           title.strip(' ._-'), True)
    match = WEAK.match(name)
    if match:
        number = int(match.group('e'))
        return Episode('', None, number, number,
                       name[match.end():].strip(' ._-'), False)
    return None


class Finder:
    def __init__(self, listdir, extensions, next_season=True, alphabetical=False):
        self.listdir = listdir
        self.extensions = tuple(ext.lower() for ext in extensions)
        self.next_season = next_season
        self.alphabetical = alphabetical

    def videos(self, folder):
        return sorted((name for name in self.listdir(folder)[1]
                       if name.lower().endswith(self.extensions)
                       and not name.startswith('.')
                       and not JUNK.search(stem(name))), key=natural)

    def find(self, path):
        """Return the path of the next episode or None"""
        folder, name = split(path)
        current = parse(stem(name))
        if current is None:
            return self._alphabetical(folder, name) if self.alphabetical else None
        return (self._same_folder(folder, name, current)
                or self._episode_folders(folder, current)
                or (self._next_season(folder, current) if self.next_season else None))

    def _alphabetical(self, folder, name):
        later = [video for video in self.videos(folder) if natural(video) > natural(name)]
        return folder + later[0] if later else None

    @staticmethod
    def _follows(current, other):
        if other is None or other.strong != current.strong or other.show != current.show:
            return False
        if not current.strong:
            return other.first == current.last + 1
        if (other.season is None) != (current.season is None):
            return False
        return (other.season or 0, other.first) > (current.season or 0, current.last)

    def _pick(self, current, names, extension=None):
        """The lowest following episode; same file type wins between versions"""
        found = [(parse(stem(name) if extension else name), name) for name in names]
        found = [(episode, name) for episode, name in found
                 if self._follows(current, episode)
                 and (self.next_season or episode.season == current.season)]
        if not found:
            return None
        return min(found, key=lambda pair: (
            pair[0].season or 0, pair[0].first,
            bool(extension) and not pair[1].lower().endswith(extension),
            natural(pair[1])))[1]

    def _same_folder(self, folder, name, current):
        extension = '.' + name.rsplit('.', 1)[-1].lower()
        found = self._pick(current, self.videos(folder), extension)
        return folder + found if found else None

    def _episode_folders(self, folder, current):
        """One folder per episode: Show.S01E01/file.mkv, Show.S01E02/file.mkv"""
        separator = folder[-1:]
        parent, own = split(folder[:-1])
        here = parse(own)
        if not parent or here is None or not here.strong or not current.strong:
            return None
        found = self._pick(here, self.listdir(parent)[0])
        if not found:
            return None
        target = parent + found + separator
        videos = self.videos(target)
        return target + videos[0] if videos else None

    def _next_season(self, folder, current):
        separator = folder[-1:]
        parent, own = split(folder[:-1])
        season = season_of(own)
        if not parent or season is None:
            return None
        show = normal(SEASON_FOLDER.split(own)[0])
        later = sorted((season_of(name), natural(name), name)
                       for name in self.listdir(parent)[0]
                       if (season_of(name) or 0) > season
                       and parse(name) is None
                       and normal(SEASON_FOLDER.split(name)[0]) == show)
        for _, _, name in later:
            target = parent + name + separator
            episodes = [(parse(stem(video)), video) for video in self.videos(target)]
            episodes = [(episode.first, natural(video), video)
                        for episode, video in episodes
                        if episode and episode.strong == current.strong]
            if episodes:
                return target + min(episodes)[2]
        return None


def art(folder, name, listdir):
    """Pictures lying next to the video"""
    files = {file.lower(): file for file in listdir(folder)[1]}
    base = stem(name).lower()
    wanted = {
        'thumb': (base + '-thumb', base, 'folder', 'poster'),
        'tvshow.poster': ('poster', 'folder'),
        'tvshow.fanart': ('fanart',),
    }
    found = {}
    for kind, names in wanted.items():
        for candidate in (n + ext for n in names for ext in ('.jpg', '.png', '.tbn')):
            if candidate in files:
                found[kind] = folder + files[candidate]
                break
    return found


def describe(path, listdir):
    """Episode details in the form Up Next expects"""
    folder, name = split(path)
    parent, own = split(folder[:-1])
    episode = parse(stem(name))
    season = season_of(own)
    show_folder = split(parent[:-1])[1] if season is not None else own
    details = {
        # Up Next only compares these. Text can't be mistaken for a library ID.
        'episodeid': 'file:' + path,
        'tvshowid': 'folder:' + (parent if season is not None else folder),
        'title': stem(name),
        'showtitle': show_folder or own,
        'season': '', 'episode': '',
        'plot': '', 'playcount': 0, 'rating': None, 'firstaired': '',
        'art': art(folder, name, listdir),
    }
    if episode:
        details['episode'] = episode.first
        details['season'] = (episode.season if episode.season is not None
                             else season if season is not None else 1)
        readable = re.sub(r'[._]+', ' ', episode.title).strip()
        details['title'] = readable or stem(name)
    return details
