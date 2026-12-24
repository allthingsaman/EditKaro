"""EK-016 phase 4: steps side by side (`python run.py together <project>`), and its small planner."""
import io
import threading
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from editkaro import card, graphics, together
from editkaro.common import DEFAULT_SETTINGS

FREE = {'name': 'Card', 'driver': '1', 'total_mb': 4096, 'used_mb': 100, 'busy': 0}


class Step:
    """A process that ends after so many looks at it."""

    def __init__(self, log, name, file, looks, code):
        self.log, self.name, self.left, self.returncode = log, name, looks, None
        self.code = code
        log.append(('start', name))
        file.write(f'{name} says this\n'.encode())

    def poll(self):
        self.left -= 1
        if self.left <= 0 and self.returncode is None:
            self.returncode = self.code
            self.log.append(('end', self.name))
        return self.returncode

    def terminate(self):
        self.log.append(('stopped', self.name))

    def wait(self):
        pass


class SideBySide(unittest.TestCase):
    def go(self, names, cfg=None, now=FREE, ram=8.0, looks=None, codes=None):
        log, out = [], io.StringIO()
        with mock.patch.object(card, 'state', return_value=now), redirect_stdout(out), \
                mock.patch('editkaro.style.free_memory_gb', return_value=ram):
            got = together.run(Path('p'), names, cfg or dict(DEFAULT_SETTINGS), wait_s=0,
                               start=lambda n, f: Step(log, n, f, (looks or {}).get(n, 2), (codes or {}).get(n, 0)))
        return got, log, out.getvalue()

    def most(self, log):
        now = top = 0
        for what, _ in log:
            now += 1 if what == 'start' else -1
            top = max(top, now)
        return top

    def test_the_three_checks_start_together_and_their_words_are_never_mixed(self):
        got, log, said = self.go(list(together.USUAL), looks={'qa --listen': 9, 'storyboard': 4}, codes={'qa --listen': 1})
        self.assertEqual([w for w, _ in log[:3]], ['start'] * 3)
        self.assertEqual(got, {'qa --listen': 1, 'storyboard': 0, 'captions': 0})
        self.assertLess(said.index('captions says this'), said.index('storyboard says this'))
        self.assertIn('look at: qa --listen', said)

    def test_the_way_back_one_after_the_other(self):
        _, log, said = self.go(list(together.USUAL), {**DEFAULT_SETTINGS, 'steps_together': False})
        self.assertEqual(self.most(log), 1)
        self.assertEqual([n for w, n in log if w == 'start'], list(together.USUAL))
        self.assertIn('one after the other', said)

    def test_two_steps_that_need_the_card_wait_when_they_do_not_fit(self):
        two = {**together.STEPS, 'other': {'card_mb': 2000, 'ram_gb': 0.5}}
        with mock.patch.object(together, 'STEPS', two):
            _, log, _ = self.go(['qa --listen', 'other', 'captions'])
            self.assertLess(log.index(('end', 'qa --listen')), log.index(('start', 'other')))
            self.assertLess(log.index(('start', 'captions')), log.index(('end', 'qa --listen')))      # no card needed
            _, log, _ = self.go(['qa --listen', 'other'], now={**FREE, 'total_mb': 8192})
            self.assertEqual(self.most(log), 2)                                  # a bigger card holds both
            _, log, _ = self.go(['qa --listen', 'other'], now=None)              # no card to ask: never both
            self.assertEqual(self.most(log), 1)

    def test_little_memory_free_one_at_a_time_but_never_none(self):
        got, log, _ = self.go(list(together.USUAL), ram=0.2)
        self.assertEqual((self.most(log), len(got)), (1, 3))
        self.assertEqual(self.most(self.go(list(together.USUAL), ram=None)[1]), 3)       # can't be asked: together

    def test_only_steps_that_change_nothing_the_others_read(self):
        self.assertEqual(together.chosen('qa --listen,  captions'), ['qa --listen', 'captions'])
        self.assertEqual(together.chosen('qa, qa --listen'), ['qa --listen'])            # it does all of qa too
        for bad in ('export', 'captions, polish --build', 'broll'):
            with self.assertRaises(SystemExit), redirect_stdout(io.StringIO()), mock.patch('sys.stderr', io.StringIO()):
                together.chosen(bad)

    def test_a_stop_ends_the_running_steps(self):
        log = []

        def start(n, f):
            if n == 'captions':
                raise KeyboardInterrupt
            return Step(log, n, f, 99, 0)
        with self.assertRaises(KeyboardInterrupt), redirect_stdout(io.StringIO()), \
                mock.patch.object(card, 'state', return_value=FREE), mock.patch('editkaro.style.free_memory_gb', return_value=8.0):
            together.run(Path('p'), list(together.USUAL), dict(DEFAULT_SETTINGS), start, 0)
        self.assertEqual([n for w, n in log if w == 'stopped'], ['qa --listen', 'storyboard'])

    def test_room_on_the_card(self):
        self.assertTrue(card.room(2600, FREE))
        self.assertFalse(card.room(4000, FREE))
        self.assertFalse(card.room(100, {**FREE, 'used_mb': 4000}))


class TheGraphics(unittest.TestCase):
    def draw(self, ids, free=8.0, at_once=4):
        now, most, lock = [0], [0], threading.Lock()

        def make(k):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
            time.sleep(0.01)
            with lock:
                now[0] -= 1
            return k * 10
        with mock.patch('editkaro.style.free_memory_gb', return_value=free), \
                mock.patch.object(card, 'at_once', return_value=at_once):
            got = graphics.drawn_together([(g, 'title', make, (k,)) for k, g in enumerate(ids)], quiet=True)
        self.assertEqual(got, [k * 10 for k in range(len(ids))])                 # each its own, in order
        return most[0]

    def test_a_few_at_a_time_when_there_is_room(self):
        self.assertIn(self.draw(['G1', 'G2', 'G3', 'G4', 'G5', 'G6']), range(2, graphics.AT_ONCE + 1))
        self.assertEqual(self.draw(['G1', 'G2', 'G3'], free=1.0), 1)             # little memory
        self.assertEqual(self.draw(['G1', 'G2', 'G3'], at_once=1), 1)            # the way back
        self.assertEqual(self.draw(['G1', 'G2', 'G1']), 1)                       # the same id: the same folder


if __name__ == '__main__':
    unittest.main()
