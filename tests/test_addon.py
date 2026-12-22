"""Run: python3 tests/test_addon.py   (Kodi itself is replaced by stubs)"""
import base64
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for module in ('xbmc', 'xbmcaddon', 'xbmcgui', 'xbmcplugin', 'xbmcvfs'):
    sys.modules[module] = mock.MagicMock()
sys.modules['xbmcvfs'].translatePath = lambda path: path
sys.path.insert(0, ROOT)

import service  # noqa: E402
from resources.lib import finder  # noqa: E402


def tree(*paths):
    def listdir(folder):
        rest = [p[len(folder):] for p in paths if p.startswith(folder)]
        return (sorted({r.split('/')[0] for r in rest if '/' in r}),
                [r for r in rest if '/' not in r])
    return listdir


def nxt(current, *others, **options):
    return finder.Finder(tree(current, *others), ['.mkv', '.avi'], **options).find(current)


class FinderTest(unittest.TestCase):
    def check(self, current, others, expected, **options):
        self.assertEqual(nxt(current, *others, **options), expected)

    def test_same_folder(self):
        self.check('/t/Show.S01E09.mkv', ['/t/Show.S01E10.mkv', '/t/Show.S01E11.mkv', '/t/Show.S01E10.nfo'], '/t/Show.S01E10.mkv')
        self.check('/t/show 1x02.mkv', ['/t/Show 1x03.avi'], '/t/Show 1x03.avi')
        self.check('/t/Folge 9.mkv', ['/t/Folge 10.mkv', '/t/Folge 1.mkv'], '/t/Folge 10.mkv')
        self.check('/t/01 - Pilot.mkv', ['/t/02 - Zwei.mkv'], '/t/02 - Zwei.mkv')

    def test_double_episode_and_versions(self):
        self.check('/t/A.S01E01-E02.mkv', ['/t/A.S01E02.mkv', '/t/A.S01E03.mkv'], '/t/A.S01E03.mkv')
        self.check('/t/A.S01E01E02.mkv', ['/t/A.S01E03.mkv'], '/t/A.S01E03.mkv')
        self.check('/t/A.S01E01.mkv', ['/t/A.S01E02.avi', '/t/A.S01E02.mkv'], '/t/A.S01E02.mkv')
        self.check('/t/A.S01E01-1080p.mkv', ['/t/A.S01E02-1080p.mkv'], '/t/A.S01E02-1080p.mkv')
        self.check('/t/A - S01E01 - 24 Hours.mkv', ['/t/A - S01E02 - B.mkv'], '/t/A - S01E02 - B.mkv')

    def test_no_false_hits(self):
        self.check('/t/A.S01E01.mkv', ['/t/B.S01E02.mkv'], None)
        self.check('/t/Alien.mkv', ['/t/Aliens.mkv'], None)
        self.check('/t/12 Monkeys.mkv', ['/t/21 Jump Street.mkv'], None)
        self.check('/t/A.S01E01.mkv', ['/t/A.S01E02.sample.mkv'], None)
        self.check('/t/A.S01E03.mkv', ['/t/A.S01E01.mkv'], None)

    def test_seasons(self):
        a, b = 'smb://nas/A/Staffel 1/A S01E10.mkv', 'smb://nas/A/Staffel 2/A S02E01.mkv'
        self.check(a, [b, 'smb://nas/A/Staffel 10/A S10E01.mkv'], b)
        self.check(a, [b], None, next_season=False)
        self.check('/t/A.S01E10.mkv', ['/t/A.S02E01.mkv'], '/t/A.S02E01.mkv')
        self.check('/t/A.S01E10.mkv', ['/t/A.S02E01.mkv'], None, next_season=False)
        self.check('/t/A.S01/A.S01E10.mkv', ['/t/B.S02/B.S02E01.mkv'], None)

    def test_folder_per_episode(self):
        self.check('/t/A.S01E01.GRP/abc-a101.mkv', ['/t/A.S01E02.GRP/abc-a102.mkv'], None)
        self.check('/t/A.S01E01.GRP/a.s01e01.mkv', ['/t/A.S01E02.GRP/a.s01e02.mkv'], '/t/A.S01E02.GRP/a.s01e02.mkv')

    def test_alphabetical(self):
        self.check('/t/Alien.mkv', ['/t/Brazil.mkv'], '/t/Brazil.mkv', alphabetical=True)

    def test_describe(self):
        files = tree('/A/Season 2/A.S02E03.Der_Titel.mkv', '/A/Season 2/A.S02E03.Der_Titel-thumb.jpg')
        info = finder.describe('/A/Season 2/A.S02E03.Der_Titel.mkv', files)
        self.assertEqual((info['showtitle'], info['season'], info['episode'], info['title']), ('A', 2, 3, 'Der Titel'))
        self.assertTrue(info['art']['thumb'].endswith('-thumb.jpg'))


class SignalTest(unittest.TestCase):
    def test_payload_is_understood_by_upnext(self):
        sent = []
        paths = tree('/t/A.S01E01.mkv', '/t/A.S01E02.mkv')
        with mock.patch.object(service, 'in_library', return_value=False), \
                mock.patch.object(service, 'playlist_has_next', return_value=False), \
                mock.patch.object(service, 'extensions', return_value=['.mkv']), \
                mock.patch.object(service.xbmcvfs, 'listdir', paths), \
                mock.patch.object(service, 'rpc', lambda m, p: sent.append((m, p))):
            service.report('/t/A.S01E01.mkv')
        method, params = sent[0]
        self.assertEqual((method, params['message']), ('JSONRPC.NotifyAll', 'upnext_data'))
        data = json.loads(base64.b64decode(params['data'][0]))
        self.assertEqual(data['play_url'], '/t/A.S01E02.mkv')
        self.assertNotEqual(data['current_episode']['episodeid'], data['next_episode']['episodeid'])


if __name__ == '__main__':
    unittest.main()
