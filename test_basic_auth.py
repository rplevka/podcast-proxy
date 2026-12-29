from unittest.mock import Mock, patch

import pytest
from flask import Flask

import config
from database import PodcastDatabase
from downloader import Downloader
from feed_auth import basic_auth_for_url, parse_feed_credentials, split_url_credentials
from models import Feed, db
from rss_sync import RSSSync


SAMPLE_RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Private Feed</title>
    <link>https://example.com</link>
    <description>Private description</description>
    <item>
      <title>Episode 1</title>
      <guid>episode-1</guid>
      <enclosure url="https://example.com/media/episode-1.mp3" length="12345" type="audio/mpeg"/>
    </item>
  </channel>
</rss>
"""


@pytest.fixture
def app():
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['TESTING'] = True
    db.init_app(app)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


def test_split_url_credentials_extracts_userinfo():
    clean, username, password = split_url_credentials(
        'https://alice:s%3Acret@example.com/feed.xml?lang=en'
    )
    assert clean == 'https://example.com/feed.xml?lang=en'
    assert username == 'alice'
    assert password == 's:cret'


def test_split_url_credentials_without_userinfo_is_noop():
    url = 'https://example.com/feed.xml'
    assert split_url_credentials(url) == (url, None, None)


def test_parse_feed_credentials_uses_explicit_values():
    url, username, password = parse_feed_credentials(
        {'auth_username': 'bob', 'auth_password': 'pass'}, 'https://example.com/feed.xml'
    )
    assert url == 'https://example.com/feed.xml'
    assert username == 'bob'
    assert password == 'pass'


def test_parse_feed_credentials_falls_back_to_url_userinfo():
    url, username, password = parse_feed_credentials(
        {}, 'http://alice:secret@example.com/feed.xml'
    )
    assert url == 'http://example.com/feed.xml'
    assert username == 'alice'
    assert password == 'secret'


def test_parse_feed_credentials_rejects_password_without_username():
    with pytest.raises(ValueError, match='auth_username is required'):
        parse_feed_credentials({'auth_password': 'secret'}, 'https://example.com/feed.xml')


def test_basic_auth_only_matches_feed_origin():
    assert basic_auth_for_url(
        'https://example.com:443/feed.xml', 'alice', 'secret'
    ) == ('alice', 'secret')
    assert basic_auth_for_url(
        'https://example.com/feed.xml', 'alice', 'secret', 'https://example.com/media/a.mp3'
    ) == ('alice', 'secret')
    assert basic_auth_for_url(
        'https://example.com/feed.xml', 'alice', 'secret', 'https://cdn.example.net/a.mp3'
    ) is None
    assert basic_auth_for_url('https://example.com/feed.xml', None, 'secret') is None


def test_feed_to_dict_hides_password_by_default(app):
    feed = Feed(
        original_url='https://example.com/feed.xml',
        auth_username='alice',
        auth_password='secret',
    )
    db.session.add(feed)
    db.session.commit()

    public = feed.to_dict()
    assert public['has_auth'] is True
    assert 'auth_password' not in public
    assert 'auth_username' not in public

    internal = feed.to_dict(include_credentials=True)
    assert internal['auth_username'] == 'alice'
    assert internal['auth_password'] == 'secret'


def test_database_stores_and_preserves_feed_credentials(app):
    database = PodcastDatabase()
    feed_id = database.add_feed(
        'https://example.com/feed.xml',
        {'title': 'Original', 'auth_username': 'alice', 'auth_password': 'secret'},
    )

    # Sync metadata updates must not erase stored credentials.
    database.add_feed('https://example.com/feed.xml', {'title': 'Updated'})
    feed = database.get_feed(feed_id, include_credentials=True)
    assert feed is not None
    assert feed['title'] == 'Updated'
    assert feed['auth_username'] == 'alice'
    assert feed['auth_password'] == 'secret'
    assert feed['has_auth'] is True

    database.add_feed(
        'https://example.com/feed.xml',
        {'auth_username': 'bob', 'auth_password': 'newpass'},
    )
    feed = database.get_feed(feed_id, include_credentials=True)
    assert feed is not None
    assert feed['auth_username'] == 'bob'
    assert feed['auth_password'] == 'newpass'


def test_rss_sync_sends_basic_auth_and_keeps_credentials(app):
    database = PodcastDatabase()
    feed_id = database.add_feed(
        'https://example.com/feed.xml',
        {'auth_username': 'alice', 'auth_password': 'secret'},
    )
    response = Mock(content=SAMPLE_RSS)
    response.raise_for_status = Mock()

    with patch('rss_sync.requests.get', return_value=response) as mock_get:
        result = RSSSync(database).sync_feed(feed_id)

    assert result == {'success': True, 'episode_count': 1}
    assert mock_get.call_args.kwargs['auth'] == ('alice', 'secret')
    feed = database.get_feed(feed_id, include_credentials=True)
    assert feed is not None
    assert feed['title'] == 'Private Feed'
    assert feed['auth_username'] == 'alice'
    assert feed['auth_password'] == 'secret'
    episodes = database.get_episodes(feed_id)
    assert len(episodes) == 1
    assert episodes[0]['original_url'] == 'https://example.com/media/episode-1.mp3'


class FakeAudioResponse:
    headers = {'content-type': 'audio/mpeg', 'content-length': '23'}

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size=8192):
        yield b'ID3' + b'\x00' * 20


def test_downloader_sends_auth_only_to_feed_origin(app, monkeypatch, tmp_path):
    monkeypatch.setattr(config, 'DOWNLOADS_DIR', str(tmp_path))
    database = PodcastDatabase()
    feed_id = database.add_feed(
        'https://example.com/feed.xml',
        {'auth_username': 'alice', 'auth_password': 'secret'},
    )
    database.add_episode(
        feed_id,
        {
            'guid': 'episode-1',
            'title': 'Episode 1',
            'url': 'https://example.com/media/episode-1.mp3',
            'file_size': 23,
        },
    )
    episode = database.get_episodes(feed_id)[0]
    downloader = Downloader(database)
    monkeypatch.setattr(
        downloader.validator,
        'validate_downloaded_file',
        lambda path: (True, 'ok'),
    )

    with patch('downloader.requests.get', return_value=FakeAudioResponse()) as mock_get:
        downloader.download_episode(episode['id'])

    assert mock_get.call_args.kwargs['auth'] == ('alice', 'secret')

    # A different origin must not receive the feed's credentials.
    database.add_episode(
        feed_id,
        {
            'guid': 'episode-2',
            'title': 'Episode 2',
            'url': 'https://cdn.example.net/media/episode-2.mp3',
            'file_size': 23,
        },
    )
    episodes = {ep['guid']: ep for ep in database.get_episodes(feed_id)}
    with patch('downloader.requests.get', return_value=FakeAudioResponse()) as mock_get:
        downloader.download_episode(episodes['episode-2']['id'])

    assert mock_get.call_args.kwargs['auth'] is None
