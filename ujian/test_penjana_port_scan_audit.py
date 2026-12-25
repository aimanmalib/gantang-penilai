"""Port scan answers worked out by hand."""
import json

import pytest

from penilai import pasangan, tetapan

GEN = pasangan.load("port-scan-audit", tetapan.load())
TABLE = [[22, "open"], [80, "filtered"], [443, "open"], [3306, "closed"]]
FINDINGS = [[22, "open", "5.3"], [445, "closed", "9.8"], [8080, "open", "7.5"]]

BY_HAND = [
    # 23 and 3389 are not on the list; 443 may be open but need not be
    ({"seen": [22, 23, 3389], "allowed": [22, 443]}, {"passed": False, "count": 2}),
    ({"seen": [22], "allowed": [22, 443]}, {"passed": True, "count": 0}),
    # a filtered port is not open
    ({"table": TABLE, "asked": 443}, {"exposed": True, "count": 2}),
    ({"table": TABLE, "asked": 80}, {"exposed": False, "count": 2}),
    # 80 and 8080 are new, 21 is gone; the limit itself is allowed
    ({"before": [21, 22], "after": [22, 80, 8080], "limit": 2}, {"passed": True, "count": 2, "port": 8080}),
    ({"before": [21, 22], "after": [22, 80, 8080], "limit": 1}, {"passed": False, "count": 2, "port": 8080}),
    # the minimum itself is recent enough
    ({"services": [[80, "2.6"], [8080, "2.4"], [8443, "3.1"]], "least": "2.6"}, {"passed": False, "count": 1, "port": 8080}),
    ({"services": [[80, "2.6"], [8080, "2.4"], [8443, "3.1"]], "least": "2.4"}, {"passed": True, "count": 0, "port": 8080}),
    # 30 x 2,000 = 60,000 probes at 10 a second = 6,000 s
    ({"hosts": 30, "ports": 2000, "speed": 10, "limit": 100}, {"passed": True, "duration": "1 h 40 min"}),
    ({"hosts": 30, "ports": 2000, "speed": 10, "limit": 99}, {"passed": False, "duration": "100 minutes"}),
    # 9.8 stands on a closed port; the limit itself is too much
    ({"findings": FINDINGS, "limit": "7.6"}, {"passed": True, "score": "7.5"}),
    ({"findings": FINDINGS, "limit": "7.5"}, {"passed": False, "score": "7.5"}),
]


@pytest.mark.parametrize("facts, answer", BY_HAND)
def test_second_path_by_hand(facts, answer):
    assert pasangan._answer(GEN, GEN.second(facts)) == pasangan._answer(GEN, answer)


def test_the_node_publishes_no_answer_format():
    """The field names are our own. When the node starts to publish a format, a new fixture makes this test ask for a look at them."""
    seen = json.loads((tetapan.ROOT / "ujian" / "fikstur" / "intent" / "PORT_SCAN_AUDIT.json").read_text())
    assert seen["class"] == "judgment" and seen["request"] is None and seen["response"] is None


def test_every_question_carries_the_results_and_asks_for_no_scan():
    for template in GEN.templates["train"] + GEN.templates["test"]:
        assert any(f"{{{slot}}}" in template["prompt"] for slot in ("seen", "table", "after", "services", "findings", "hosts")), template["id"]
