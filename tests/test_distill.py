"""The pieces of the distillation experiment that decide whether its numbers can be trusted:
the eval-leakage filter, the split by passage, the label mask and the shared rewrite cleaning."""
import json

import numpy as np

from distill.common import eval_pages, group_split, mask_prompt, target_from_raw, too_similar
from distill.make_questions import choose_passages
from rag import clean_rewrite


def test_clean_rewrite_adds_the_other_word_and_falls_back():
    assert clean_rewrite("staj?", '"Who finds the traineeship host?"\nextra') == "Who finds the traineeship host? (internship)"
    assert clean_rewrite("internship grant", "Internship grant in Italy") == "Internship grant in Italy (traineeship)"
    assert clean_rewrite("visa?", "") == "visa?"            # empty model output: search with the question
    assert clean_rewrite("visa?", "ok") == "visa?"          # too short to be a query


def test_target_is_the_first_line_without_quotes():
    assert target_from_raw('"Is Spain eligible for Erasmus+?"\n\nNote: ...') == "Is Spain eligible for Erasmus+?"
    assert target_from_raw("") == ""


def test_mask_prompt_hides_only_the_prompt():
    assert mask_prompt([1, 2, 3, 4, 5], 3) == [-100, -100, -100, 4, 5]


def test_group_split_keeps_passages_on_one_side():
    rows = [{"chunk": c, "question": f"q{c}-{i}"} for c in range(30) for i in range(3)]
    train, dev = group_split(rows, dev_share=0.1)
    assert len(train) + len(dev) == len(rows)
    assert not {r["chunk"] for r in train} & {r["chunk"] for r in dev}
    assert len({r["chunk"] for r in dev}) == 3


def test_too_similar_flags_near_copies():
    vectors = {"a": [1, 0], "a2": [0.99, 0.05], "b": [0, 1]}
    embed = lambda texts: np.array([vectors[t] for t in texts])
    assert too_similar(["a2", "b"], ["a"], embed) == [True, False]


def test_no_training_passage_comes_from_an_eval_page():
    chunks = json.load(open("demo/chunks.json", encoding="utf-8"))
    chosen, _ = choose_passages(chunks)
    banned = eval_pages()
    assert banned and chosen
    assert not any((chunks[i][0], chunks[i][1]) in banned for i in chosen)
