"""Regenerate local predictions and recompute metrics, including body-bound reviews."""
from app.cli import make_answers
from scripts.build_passes import DATA, save
from scripts.evaluate import load, evaluate


def replay():
    for name in ('adaption','pass2','combined','blind','unseen','final','check2',
                 'pass3/spam','pass3/followups','pass3','development','heldout','inbox'):
        base = DATA/name
        src, dst = base/'inputs.json', base/'answers.json'
        save(dst, make_answers(load(src)))
        reviews = base/'reviews.json'
        result = evaluate(dst, base/'labels.json', src, reviews if reviews.exists() else None)
        save(base/'metrics.json',result)
        print(name, result['matched'], round(result['macro_f1'], 3))


if __name__ == "__main__":
    replay()
