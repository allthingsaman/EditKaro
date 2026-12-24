"""EK-017 phase 1: the pace of YouTube's videos with several downloads at once, YouTube's words, and the estimate of a
search (places x measured seconds). Made-up names and numbers; no internet, no long waits."""
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from editkaro import downloads, estimate, library_files as lf, youtube


def link(vid):
    return f'https://www.youtube.com/watch?v={vid:0>11}'


class ThePace(unittest.TestCase):
    """Real threads and a real clock, a pace of a tenth of a second."""

    def setUp(self):
        self.starts, lock = [], threading.Lock()

        def run(cmd, timeout):
            with lock:
                self.starts.append((time.monotonic(), str(cmd[-1])))
            time.sleep(0.25)                                 # (a download takes longer than the pace: they overlap)
            return subprocess.CompletedProcess(cmd, 0, '', '')
        self.patches = [mock.patch.object(youtube, '_run', run), mock.patch.object(youtube, 'pace', lambda: 0.1),
                        mock.patch.dict(os.environ, {'EDITKARO_DOWNLOADS': ''})]
        for p in self.patches:
            p.start()
        downloads.reset()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        downloads.reset()

    def fetch(self, url):
        return youtube.run(url).returncode or 'there'

    def test_one_start_at_a_time_across_all_workers(self):
        t0 = time.monotonic()
        downloads.fetch_many([downloads.job(self.fetch, link(f'hanuman{i}')) for i in range(9)], 3)
        took = time.monotonic() - t0
        at = sorted(t for t, _ in self.starts)
        self.assertEqual(len(at), 9)
        # the k-th never starts before its turn (a busy computer may start one late: then two are closer than the pace)
        self.assertGreaterEqual(min(t - t0 - k * 0.1 for k, t in enumerate(at)), -0.02)
        self.assertLess(took, 9 * 0.25)                      # and still several at once

    def test_only_youtubes_videos_wait_for_their_turn(self):
        t0 = time.monotonic()
        for url in ('ytsearch8:Hanuman leap Ramayan', 'https://www.dailymotion.com/video/x7sita', link('ravan')):
            self.fetch(url)
        self.assertLess(time.monotonic() - t0, 0.25 * 3 + 0.09)     # no turn waited for: the first video goes at once


class ThePaceSetting(unittest.TestCase):
    def test_six_seconds_unless_you_say_otherwise(self):
        with mock.patch.dict(os.environ, {'EDITKARO_PACE': ''}):
            for cfg, want in (({}, 6.0), ({'download_pace_s': 0}, 0.0), ({'download_pace_s': 9.5}, 9.5),
                              ({'download_pace_s': None}, 6.0), ({'download_pace_s': 'fast'}, 6.0)):
                with mock.patch.object(youtube, 'settings', lambda: cfg):
                    self.assertEqual(youtube.pace(), want, cfg)


class YouTubesWords(unittest.TestCase):
    """What is said about us (too much, a check, an ended login) never makes a video gone."""
    ABOUT_US = ('ERROR: [youtube] a: HTTP Error 429: Too Many Requests',
                "ERROR: [youtube] a: Sign in to confirm you're not a bot. Use --cookies",
                "ERROR: [youtube] a: Video unavailable. This content isn't available, try again later. Your account has been "
                'rate-limited by YouTube for up to an hour.',
                'ERROR: [youtube] a: This video is unavailable. YouTube is requiring a captcha challenge before playback',
                youtube.RESTING)
    ABOUT_THE_VIDEO = ('ERROR: [youtube] a: Private video. Sign in if you\'ve been granted access to this video',
                       'ERROR: [youtube] a: Video unavailable. This video has been removed by the uploader')

    def test_about_us(self):
        for words in self.ABOUT_US:
            self.assertNotEqual(lf.classify(words)[0], 'gone', words)
        for words in self.ABOUT_US[:-1]:
            self.assertTrue(youtube.asks_to_slow_down(words), words)

    def test_a_dead_login_makes_no_video_gone(self):
        words = ('WARNING: [youtube] The provided YouTube account cookies are no longer valid. They have likely been rotated\n'
                 'ERROR: [youtube] a: This video is unavailable')
        self.assertNotEqual(lf.classify(words)[0], 'gone')

    def test_about_the_video(self):
        for words in self.ABOUT_THE_VIDEO:
            self.assertEqual(lf.classify(words)[0], 'gone', words)
            self.assertFalse(youtube.asks_to_slow_down(words), words)
        self.assertFalse(youtube.asks_to_slow_down('ERROR: [youtube] a: Sign in to confirm your age'))


class TheEstimate(unittest.TestCase):
    def test_before_the_first_measured_search_the_numbers_of_the_task(self):
        """23 Dec 2026: 39 places in 52 minutes; 131 places that night: 2 h 45 min without the refusals (4 h 15 with)."""
        from editkaro import broll
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(broll, 'stop_on', lambda: False):
                s = estimate.speeds(d)
            self.assertEqual(s['from'], 'the search of 23 December 2026')
            self.assertAlmostEqual(estimate.seconds(39, s=s) / 60, 52, delta=5)
            self.assertAlmostEqual(estimate.seconds(131, s=s) / 3600, 2.75, delta=0.1)
            self.assertEqual(estimate.about(estimate.seconds(131, s=s)), '2 h 45 min')
            with mock.patch.object(broll, 'stop_on', lambda: True):             # (phase 2: a clear match ends a place)
                s = estimate.speeds(d)
            self.assertEqual(estimate.about(estimate.seconds(131, s=s)), '2 h')
            self.assertLess(estimate.seconds(100, s=s), 2 * 3600)

    def test_measured_on_the_last_searches(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'lanka'
            p.mkdir()

            def line(day, **counts):
                return json.dumps({'command': 'broll', 'options': [], 'start': f'2026-12-{day}T10:00:00', 'seconds': 700,
                                   'ok': True, 'counts': counts})
            one = {'places': 10, 'videos': 20, 'pictures': 4000, 'video_s': 200, 'picture_s': 200, 'rest_s': 100,
                   'search_s': 600}
            (p / 'timing.jsonl').write_text('\n'.join([
                line(20, **{**one, 'video_s': 9999}), line(21, **one), line(22, **one), line(23, **one),
                line(24, places=1, videos=2, pictures=9, video_s=900, picture_s=1, search_s=901),       # too small to count
                json.dumps({'command': 'cut', 'options': [], 'start': '2026-12-24T11:00:00', 'seconds': 5})]), encoding='utf-8')
            s = estimate.speeds(d)
        self.assertEqual(s['from'], 'your last 3 searches')
        self.assertEqual((s['videos_a_place'], s['pictures_a_video'], s['video_s'], s['picture_s'], s['place_s']),
                         (2.0, 200.0, 10.0, 0.05, 10.0))            # (the wait for YouTube at the end is no speed)
        self.assertEqual(estimate.place_seconds(s), 2 * (10 + 200 * 0.05) + 10)

    def test_it_is_corrected_by_the_search_itself(self):
        s = {**estimate.FIRST, 'from': 'x'}
        run = estimate.Running(100, 0, s)
        one = estimate.place_seconds(s)
        self.assertAlmostEqual(run.left(), 100 * one, delta=1)
        lines = sum(run.place() for _ in range(50))
        self.assertEqual(lines, 5)
        run.t0 = time.monotonic() - 50 * one * 2                    # twice as slow as thought
        self.assertGreater(run.left(), 50 * one * 1.7)
        self.assertLess(run.left(), 50 * one * 2)
        self.assertGreater(run.left(10), run.left())                # the videos in the line cost time too
        self.assertIn('10 videos YouTube refused wait for another try', run.line(10))
        with mock.patch.object(estimate, 'clock'):
            self.assertRegex(run.finish(), r'the first estimate was 2 h 05 min')

    def test_quick_places_say_nothing_about_the_ones_on_the_internet(self):
        """The real check of 24 Dec 2026: 40 quick places in 4 minutes, then 5 minutes for each place on the internet, and
        it said "17 min left" for the last time with 45 to go."""
        now = [1000.0]
        with mock.patch.object(estimate.time, 'monotonic', lambda: now[0]):
            run = estimate.Running(12, 48, {**estimate.FIRST, 'from': 'x'})
            for _ in range(40):
                now[0] += 6
                run.place(quick=True)
            self.assertAlmostEqual(run.left() / 60, 12 * run.one / 60 + 0.8, delta=0.5)       # (nothing learned yet)
            said = []
            for _ in range(6):
                now[0] += 300
                said.append(run.place())
            self.assertEqual(said, [False, True, False, True, False, True])     # 10 minutes: a line, whatever the count
            self.assertGreater(run.left(), 6 * 200)
            self.assertLess(run.left(), 6 * 300 + 60)

    def test_times_as_people_say_them(self):
        self.assertEqual([estimate.about(x) for x in (20, 60, 12 * 60, 29 * 60, 33 * 60, 59 * 60, 3600, 100 * 60)],
                         ['under a minute', '1 min', '12 min', '29 min', '35 min', '1 h', '1 h', '1 h 40 min'])

    def test_side_by_side_counts_once(self):
        estimate.start()

        def one():
            with estimate.measured('video'):
                time.sleep(0.2)
        ts = [threading.Thread(target=one) for _ in range(3)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertLess(estimate.numbers()['video_s'], 0.45)


if __name__ == '__main__':
    unittest.main()
