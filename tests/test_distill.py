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


def test_parse_json_reads_json_inside_prose():
    from distill.common import BadJSON, parse_json
    assert parse_json('Sure!\n```json\n{"items": [{"passage": 1}]}\n```') == {"items": [{"passage": 1}]}
    for bad in ("no json here", '{"items": [}'):
        try:
            parse_json(bad)
            assert False, "should have raised"
        except BadJSON:
            pass


def test_ask_retries_without_json_mode(monkeypatch):
    import distill.make_questions as mq
    from distill.common import BadJSON
    calls = []

    def fake_call(model, system, user, json_mode=False, **extra):
        calls.append(json_mode)
        if json_mode:
            raise BadJSON("json_validate_failed")
        return 'Here: {"items": [{"passage": 1, "tr": "staj hibesi"}]}', 900

    monkeypatch.setattr(mq, "groq_call", fake_call)
    items, tokens = mq.ask("Passage 1: ...")
    assert calls == [True, False] and items[0]["tr"] == "staj hibesi" and tokens == 900


def test_read_jsonl_skips_a_half_written_line(tmp_path):
    from distill.common import read_jsonl
    path = tmp_path / "labels.jsonl"
    path.write_text('{"question": "a"}\n\n{"question": "b"}\n{"question": "c', encoding="utf-8")
    assert [r["question"] for r in read_jsonl(path)] == ["a", "b"]


def test_short_prompt_is_much_shorter_and_keeps_the_question():
    from distill.common import SHORT_PROMPT, messages
    from rag import REWRITE_PROMPT
    full, short = messages("staj hibesi?"), messages("staj hibesi?", "How much?", prompt="short")
    assert full[0]["content"] == REWRITE_PROMPT and short[0]["content"] == SHORT_PROMPT
    assert len(SHORT_PROMPT) * 5 < len(REWRITE_PROMPT)
    assert short[1] == {"role": "user", "content": "staj hibesi?"} and short[2]["role"] == "assistant"


def test_messages_rejects_unknown_prompt():
    # on Windows os.getenv("PROMPT") is "$P$G"; an unknown value must fail, not silently pick a prompt
    import pytest
    from distill.common import messages
    with pytest.raises(ValueError):
        messages("q", prompt="$P$G")


def test_split_id_ignores_order_and_sees_changes():
    from distill.common import split_id
    a = [{"question": "x"}, {"question": "y"}]
    assert split_id(a) == split_id(list(reversed(a)))
    assert split_id(a) != split_id(a + [{"question": "z"}])


def test_mcnemar_exact():
    from distill.paired import mcnemar_p
    assert mcnemar_p(0, 0) == 1.0
    assert abs(mcnemar_p(5, 0) - 0.0625) < 1e-12          # 2 * (1/2)^5
    assert mcnemar_p(3, 7) == mcnemar_p(7, 3)
    assert mcnemar_p(4, 4) == 1.0
