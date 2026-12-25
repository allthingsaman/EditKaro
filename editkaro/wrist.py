"""EK-031: a watch or its strap stays sharp with your hand. The outline models take a black watch for a part of the room now and then,
so it went into the blur for some pictures. At every picture the model looks at:

  1. is there something beside your outline, touching it, that is not in the learned empty room (and no shadow on it)? 7 ms beside the
     model's 90 to 150; nearly always there is nothing, and that was all;
  2. is it at a wrist? The hand finder (gestures.py, 15 ms on the processor) looks around it: a circle over the wrist and the start of the
     forearm;
  3. then it is a part of you. From there it is followed from picture to picture, so it doesn't come and go with the hand finder.

Never the room: a spot that looks like the learned room, or was never learned, stays out, so there is no ring of sharp wall around a hand. A
black watch in front of a black bag can't be told from it: it stays as the model has it. settings "blur_keep_wrist": false = off."""
import numpy as np

VERSION = 1                 # of the way it is done: a copy made another way is made again
SMALL_W = 480               # the look for something left out: pictures this wide
OTHER = 90                  # wall_match (0-255) under this: surely not the wall
LEFT_OUT = 110              # your outline (0-255) under this: not counted as you
GAP_MIN, THICK = 60, 3.5    # the smallest thing that counts, in pixels of the small picture (31 x 31 at 1920), and how far its middle is
                            # from its edge at least (14 at 1920): a watch is a patch, a line of wall along an arm is not
LIGHT = (0.33, 1.45, 0.30)  # the same room in another light (your arm's shadow, the camera brighter): from .. to this much of its light, and
                            # its colour (the three channels at most this share apart). Measured: shadows 0.6-0.76, a watch 0.12 or 2.7
LOOK_H = 0.62               # the hand is looked for in a square this high (of the picture) around it
DARK = 90                   # darker than a room that is this dark itself (0-255): a shadow on something black, or it can't be told
SHAKE = 9                   # the room may have moved by half of this (pixels of the plate, half as big as the picture: a shaken camera, something hanging)
REACH, ALONG = 0.95, 0.40   # at the wrist = within REACH palms of a point ALONG palms down the forearm
INSIDE = 0.7                # ... with this much of it
KEEP_LOOKS = 12             # followed this many looks (0.4 s) without the hand finder seeing the hand again
ASK_EVERY = 4               # ... which is asked again after so many looks
GROW_MOST = 2.0             # it may grow by this much between two askings


def wanted(cfg):
    return cfg.get('blur_keep_wrist', True) is not False


def for_stretch(plate, cfg):
    """The step for one stretch, or None: switched off, or no learned room to compare with."""
    return Wrist(plate) if plate is not None and wanted(cfg) else None


def reach_of(points):
    """(x, y, radius) around the wrist of a hand (its 21 points): where a watch sits. The forearm goes on from the middle finger's
    base through the wrist; the finder is off by up to 40 degrees when the hand is bent, so a circle, not a narrow oval."""
    p = np.asarray(points, np.float64)
    down = p[0] - p[9]
    long = float(np.hypot(*down))
    palm = max(float(np.hypot(*(p[5] - p[17]))), 0.8 * long)
    x, y = p[0] + down / max(long, 1e-6) * ALONG * palm
    return float(x), float(y), REACH * palm


def hands_near(rgb, x, y):
    """The wrists around a point of the picture: [(x, y, radius)]."""
    import cv2

    from . import gestures
    h, w = rgb.shape[:2]
    side = int(LOOK_H * h)
    x0, y0 = (int(min(max(0, c - side / 2), max(0, size - side))) for c, size in ((x, w), (y, h)))
    crop = cv2.cvtColor(rgb[y0:y0 + side, x0:x0 + side], cv2.COLOR_RGB2BGR)
    out = []
    for palm in gestures.palms(crop)[:gestures.MAX_HANDS]:
        got = gestures.hand(crop, palm)
        if got is not None:
            cx, cy, r = reach_of(got[0])
            out.append((cx + x0, cy + y0, r))
    return out


def around(ref, size):
    """The darkest and the brightest the room is within a few pixels, channel by channel."""
    import cv2
    k = np.ones((size, size), np.uint8)
    return cv2.erode(ref, k), cv2.dilate(ref, k)


def beyond(pic, room):
    """How far (0-255) a pixel is outside of all the room shows there."""
    import cv2
    pic, (low, high) = pic.astype(np.uint8), room
    a, b, c = cv2.split(cv2.max(cv2.subtract(low, pic), cv2.subtract(pic, high)))
    return cv2.max(cv2.max(a, b), c)


class Wrist:
    """One for every stretch (it follows the watch from look to look). plate: the learned room (bgblur); without one nothing is done."""

    def __init__(self, plate, find=hands_near):
        self.plate, self.small, self.find = plate, None, find
        self.asked = self.added = 0
        self.rewind()

    def rewind(self):
        self.last, self.size, self.since = None, 0, 0       # (where it was, how big when the hand was seen, looks since)
        self.other, self.rest = None, 0                     # (what was not at a wrist, looks to leave it alone)

    def _plate_at(self, w, h):
        import cv2

        from .bgblur import plate_ready
        if self.small is None:
            def fit(x):
                return cv2.resize(x.astype(np.uint8), (w, h), interpolation=cv2.INTER_AREA)
            sp = self.plate.get('spread')
            ok = fit(self.plate['ok'] * 255) > 250           # (a room never seen there: nothing to compare with)
            self.small = plate_ready({'ref': fit(self.plate['ref']), 'ok': ok, 'spread': None if sp is None else fit(sp)})
            self.small['seen'] = np.where(ok, 255, 0).astype(np.uint8)
            self.small['around'] = around(self.small['ref'], 3)
        return self.small

    def left_out(self, pic, half):
        """The things beside your outline that are not the room: (their numbers a pixel, [number], sizes). pic, half: small."""
        import cv2

        from .bgblur import KEY_T1, PLATE_SIGMA, wall_match
        h, w = half.shape
        plate, k3 = self._plate_at(w, h), np.ones((3, 3), np.uint8)
        soft = cv2.GaussianBlur(pic, (0, 0), PLATE_SIGMA / 2)
        out = cv2.inRange(half, 0, LEFT_OUT)
        beside = cv2.dilate(cv2.bitwise_not(out), np.ones((5, 5), np.uint8))

        def things(gap):
            n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(gap, cv2.MORPH_OPEN, k3))
            big = [k for k in range(1, n) if st[k, cv2.CC_STAT_AREA] >= GAP_MIN]
            return lab, [k for k in big if cv2.countNonZero(cv2.bitwise_and(cv2.inRange(lab, k, k), beside))], st[:, cv2.CC_STAT_AREA]
        gap = cv2.bitwise_and(cv2.bitwise_and(out, plate['seen']), cv2.inRange(wall_match(soft, half, plate), 0, OTHER))
        lab, found, sizes = things(gap)
        if not found:                                        # (nearly always)
            return lab, found, sizes
        share = cv2.divide(soft, cv2.max(plate['ref'], 8), dtype=cv2.CV_32F)
        a, b, c = cv2.split(share)
        low, high = cv2.min(cv2.min(a, b), c), cv2.max(cv2.max(a, b), c)
        gap[(low > LIGHT[0]) & (high < LIGHT[1]) & (high - low < LIGHT[2] * high)] = 0
        gap[(high < 1) & (plate['ref'].max(axis=2) < DARK)] = 0
        gap[beyond(soft, plate['around']) < KEY_T1 / 2] = 0
        lab, found, sizes = things(gap)
        if found:
            deep = cv2.distanceTransform(cv2.copyMakeBorder(gap, 1, 1, 1, 1, cv2.BORDER_REPLICATE), cv2.DIST_L2, 3)[1:-1, 1:-1]
            found = [k for k in found if deep[lab == k].max() >= THICK]
        return lab, found, sizes

    def __call__(self, rgb, alpha):
        """Your outline (0-1 or 0-255, the picture's size) -> the same with what was left out at your wrist (0-255)."""
        import cv2

        from .bgblur import as8
        if self.plate is None:
            return alpha
        H, W = rgb.shape[:2]
        w, h = SMALL_W, max(2, round(SMALL_W * H / W))
        half = cv2.resize(as8(alpha), (w, h), interpolation=cv2.INTER_AREA)
        lab, found, sizes = self.left_out(cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA), half)
        self.since += 1
        self.rest -= 1
        mine, other = np.zeros((h, w), np.uint8), None if self.rest <= 0 else self.other
        near = None if self.last is None or self.since > KEEP_LOOKS else cv2.dilate(self.last, np.ones((9, 9), np.uint8))
        for k in found:
            spot = lab == k
            followed = near is not None and near[spot].mean() > 127 and sizes[k] <= GROW_MOST * self.size
            if followed and self.since % ASK_EVERY:
                mine[spot] = 255
                continue
            if other is not None and not followed and other[spot].mean() > 0.5:
                continue
            ys, xs = np.nonzero(spot)
            self.asked += 1
            seen = False
            for x, y, r in self.find(rgb, xs.mean() * W / w, ys.mean() * H / h):
                inside = np.hypot((xs + 0.5) * W / w - x, (ys + 0.5) * H / h - y) <= r
                if inside.mean() >= INSIDE:
                    mine[ys[inside], xs[inside]] = 255
                    seen = True
            if seen:
                self.since, self.size = 0, max(int(cv2.countNonZero(mine)), GAP_MIN)
            elif followed:
                mine[spot] = 255
            else:
                self.other, self.rest = cv2.dilate(spot.astype(np.uint8), np.ones((5, 5), np.uint8)), ASK_EVERY
        if not mine.any():
            return alpha
        self.last = mine
        self.added += 1
        return cv2.max(as8(alpha), self.fine(rgb, mine))

    def fine(self, rgb, mine):
        """What was found on the small picture, with the edge of the big one: only what is not the room there."""
        import cv2

        from .bgblur import KEY_T1, plate_ready
        H, W = rgb.shape[:2]
        h, w = mine.shape
        plate = plate_ready(self.plate)
        ph, pw = plate['ref'].shape[:2]                      # (the plate is half as big as the picture)
        grown = cv2.dilate(mine, np.ones((5, 5), np.uint8))
        x, y, bw, bh = cv2.boundingRect(grown)
        x0, y0, x1, y1 = int(x * pw / w), int(y * ph / h), int(np.ceil((x + bw) * pw / w)), int(np.ceil((y + bh) * ph / h))
        X0, Y0, X1, Y1 = int(x0 * W / pw), int(y0 * H / ph), int(x1 * W / pw), int(y1 * H / ph)
        part = cv2.resize(rgb[Y0:Y1, X0:X1], (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA).astype(np.int16)
        m = SHAKE                                            # (a margin, so the edge of the piece sees its neighbours too)
        ax, ay = max(0, x0 - m), max(0, y0 - m)
        low, high = around(plate['ref'][ay:y1 + m, ax:x1 + m].astype(np.uint8), SHAKE)
        cut = np.s_[y0 - ay:y1 - ay, x0 - ax:x1 - ax]
        far = beyond(part, (low[cut], high[cut]))
        sure = np.where(plate['ok'][y0:y1, x0:x1], np.clip((far - KEY_T1 / 2) / (KEY_T1 / 2), 0, 1) * 255, 0).astype(np.uint8)
        sure = cv2.morphologyEx(sure, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))        # (a hair's breadth of an edge of the room)
        sure = cv2.morphologyEx(sure, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))       # (a shine on the glass, the colour of the wall)
        there = cv2.resize(grown[y:y + bh, x:x + bw], (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
        out = np.zeros((H, W), np.uint8)
        out[Y0:Y1, X0:X1] = cv2.resize(cv2.min(sure, there), (X1 - X0, Y1 - Y0), interpolation=cv2.INTER_LINEAR)
        return out
