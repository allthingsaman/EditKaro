"""Find the exact time of a phrase in the transcript (word-accurate). (From ClipKaro's clipper/find.py.)

    python run.py find <project> "Ravan ne Sita ko"
    python run.py find <project> "Lanka" --near 470

Prints every match: the start of its first word and the end of its last word, in recording seconds
(what cut.json and `remove` use). Words are compared without case and punctuation; when nothing
matches exactly, they are compared by sound ("kya" finds "क्या").
"""
import argparse

from .common import fmt_ts, load_json, norm_token, project_dir, sound_key


def search(words, phrase, key=norm_token):
    toks = [key(norm_token(w['w'])) for w in words]
    target = [key(norm_token(t)) for t in phrase.split() if norm_token(t)]
    if not target:
        return []
    return [i for i in range(len(toks) - len(target) + 1) if toks[i:i + len(target)] == target], len(target)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('phrase')
    ap.add_argument('--near', type=float, default=None, help='only matches within 60 s of this time')
    a = ap.parse_args()
    words = load_json(project_dir(a.project) / 'transcript' / 'words.json') or []
    found = search(words, a.phrase)
    how = ''
    if found and not found[0]:
        found = search(words, a.phrase, sound_key)
        how = ' (by sound)'
    hits = 0
    for i in (found[0] if found else []):
        n = found[1]
        s, e = words[i]['s'], words[i + n - 1]['e']
        if a.near is not None and abs(s - a.near) > 60:
            continue
        ctx = ' '.join(w['w'] for w in words[max(0, i - 4):i + n + 4])
        print(f'start {s:.2f}  end {e:.2f}  ({fmt_ts(s)}){how}   ...{ctx}...')
        hits += 1
    if not hits:
        print('no match. Try fewer words (the speech model may have spelled something differently).')


if __name__ == '__main__':
    main()
