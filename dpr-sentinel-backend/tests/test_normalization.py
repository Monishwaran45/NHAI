import pytest

from dpr_sentinel.normalization.chainage import ChainageMap, format_chainage, parse_chainage
from dpr_sentinel.normalization.entities import EntityResolver, normalize_structure_type


@pytest.mark.parametrize("text,expected", [
    ("116+670", 116670), ("Km 116+670", 116670), ("Ch. 172+900", 172900), ("116/670", 116670),
    ("116.670", 116670), ("123 + 410", 123410), ("abc", None), ("", None), (None, None),
])
def test_parse_chainage(text, expected):
    assert parse_chainage(text) == expected


def test_format_chainage():
    assert format_chainage(116670) == "116+670"
    assert format_chainage(5) == "0+005"


def test_chainage_map_piecewise_offset():
    # offset +16.67 km on the first part, +16.58 km after a bypass shortens the road
    m = ChainageMap.from_pairs([(100000, 116670), (117050, 134000), (133900, 150500)])
    assert m.to_design(100000)[0] == 116670
    assert m.to_design(108525)[0] == 125335          # interpolated in segment 1
    assert m.to_design(125475)[0] == 142250          # interpolated in segment 2
    val, conf = m.to_design(200000)
    assert val is None and conf == 0.0                # far outside: refuse to extrapolate


def test_chainage_map_rejects_non_monotonic():
    m = ChainageMap.from_pairs([(100000, 116670), (110000, 112000), (120000, 136000)])
    assert len(m.existing) == 2 and m.warnings


def test_entity_resolution_variants():
    r = EntityResolver().fit(["Dediapada", "Dediyapada Bypass", "Sagbara Chokdi", "Near Sagbara", "Netrang"])
    assert r.same("Dediapada", "Dediyapada Bypass")
    assert r.same("Near Sagbara", "Sagbara Chokdi")
    assert not r.same("Netrang", "Sagbara Chokdi")


@pytest.mark.parametrize("text,expected", [
    ("Minor Bridge", "minor_bridge"), ("MNB", "minor_bridge"), ("Box Culvert", "box_culvert"),
    ("Hume pipe culvert (HPC)", "pipe_culvert"), ("Syphon", "syphon"), ("Something else", None),
])
def test_structure_type(text, expected):
    assert normalize_structure_type(text) == expected
