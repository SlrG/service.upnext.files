import base64
import json

import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib.finder import Finder, describe

ADDON_ID = 'service.upnext.files'
# Up Next drops its old data when a video starts, so report a little later
DELAY = 3
IGNORED = ('plugin://', 'http://', 'https://', 'pvr://', 'stack://', 'rtmp://',
           'rtsp://', 'udp://', 'upnp://', 'bluray://', 'dvd://', 'iso9660://',
           'udf://', 'cdda://')


def log(message, level=xbmc.LOGDEBUG):
    xbmc.log('[%s] %s' % (ADDON_ID, message), level)


def rpc(method, params):
    return json.loads(xbmc.executeJSONRPC(json.dumps(
        {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))


def in_library():
    for player in rpc('Player.GetActivePlayers', {}).get('result') or []:
        if player.get('type') == 'video':
            item = rpc('Player.GetItem', {'playerid': player['playerid']})
            item = (item.get('result') or {}).get('item') or {}
            return item.get('type') in ('episode', 'movie') and item.get('id', -1) > 0
    return False


def playlist_has_next():
    """Kodi continues by itself then, and Up Next follows the playlist"""
    playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
    return 0 <= playlist.getposition() < playlist.size() - 1


def extensions():
    skip = {'.iso', '.img', '.ifo', '.bdmv', '.mpls', '.strm', '.url', '.pvr',
            '.zip', '.rar', '.001', '.nfo', '.m3u', '.m3u8', '.pls', '.disc'}
    return [ext for ext in xbmc.getSupportedMedia('video').lower().split('|')
            if ext.startswith('.') and ext not in skip]


def send(data):
    encoded = base64.b64encode(json.dumps(data).encode()).decode('ascii')
    rpc('JSONRPC.NotifyAll', {'sender': ADDON_ID + '.SIGNAL',
                              'message': 'upnext_data', 'data': [encoded]})


def report(path):
    if path.lower().startswith(IGNORED):
        return
    if in_library() or playlist_has_next():
        log('Left to Up Next: library video or playlist')
        return
    addon = xbmcaddon.Addon(ADDON_ID)
    found = Finder(xbmcvfs.listdir, extensions(),
                   next_season=addon.getSettingBool('next_season'),
                   alphabetical=addon.getSettingBool('alphabetical')).find(path)
    if not found:
        log('No next episode found', xbmc.LOGINFO)
        return
    send({'current_episode': describe(path, xbmcvfs.listdir),
          'next_episode': describe(found, xbmcvfs.listdir),
          'play_url': found})
    log('Next episode reported to Up Next', xbmc.LOGINFO)


class Player(xbmc.Player):
    def __init__(self):
        super().__init__()
        self.started = False

    def onAVStarted(self):
        self.started = True


def main():
    monitor, player = xbmc.Monitor(), Player()
    while not monitor.waitForAbort(0.5):
        if not player.started:
            continue
        player.started = False
        try:
            path = player.getPlayingFile()
            if monitor.waitForAbort(DELAY):
                return
            # Skip if stopped or switched meanwhile; a new start sets the flag again
            if player.isPlayingVideo() and player.getPlayingFile() == path:
                report(path)
        except Exception as error:  # one odd file must not end the service
            log('Failed: %r' % error, xbmc.LOGERROR)


if __name__ == '__main__':
    main()
