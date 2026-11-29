from scenetruth.eval.types import Task
from scenetruth.scoring import score


def T(atype, answer, choices=None, tol=0, norm=None):
    return Task("t", "f", 1, "x.png", "q?", atype, choices, answer, {"tolerance": tol, "norm": norm})


def test_int_exact_and_answer_line():
    t = T("int", 7)
    assert score(t, "7")
    assert score(t, "There are seven.")
    assert score(t, "I see 3 red and 4 blue.\nANSWER: 7")
    assert not score(t, "8")
    assert not score(t, "no idea")


def test_int_tolerance():
    t = T("int", 40, tol=2)
    assert score(t, "42") and score(t, "38") and score(t, "about 41.5")
    assert not score(t, "43")


def test_choice_text_and_letter():
    t = T("choice", "left", ["left", "right", "above", "below"])
    assert score(t, "Left.")
    assert score(t, "A")
    assert score(t, "The circle is to the left of the square.")
    assert not score(t, "right")
    assert not score(t, "left or right")


def test_str_normalised():
    t = T("str", "Apples")
    assert score(t, "apples") and score(t, "ANSWER: the Apples.")
    assert not score(t, "apple pie")


def test_time_on_12h_dial_with_tolerance():
    t = T("str", "11:58", tol=5, norm="time")
    assert score(t, "12:02") and score(t, "11:55")
    assert not score(t, "12:05")


def test_true_answer_always_scores():
    for t in [T("int", 0), T("choice", "B", ["A", "B"]), T("str", "x9"), T("str", "3:15", norm="time")]:
        assert score(t, str(t.answer))
