from hunar import gates

ASSETS = {"P-101": {"tag": "P-101"}, "CV-204": {"tag": "CV-204"}, "C-301": {"tag": "C-301"}}


def test_tags_normalise():
    for raw in ("P-101", "p 101", "P101", "p_101", " P-0101 "):
        assert gates.canonical_tag(raw) == "P-101", raw
    assert gates.canonical_tag("cv204") == "CV-204"
    assert gates.canonical_tag("pump") is None


def test_unknown_tag_suggests():
    asset, near = gates.find_asset("P-102", ASSETS)
    assert asset is None and near
    asset, _ = gates.find_asset("p 101", ASSETS)
    assert asset["tag"] == "P-101"


def test_digits_in_many_languages():
    assert gates.digits_spoken("lock number 47 laga diya") == "47"
    assert gates.digits_spoken("lock number chaar saat") == "47"
    assert gates.digits_spoken("लॉक नंबर ४७") == "47"
    assert gates.digits_spoken("lock naalu ezhu pottachu") == "47"
    assert gates.digits_spoken("lock ௪௭") == "47"
    assert gates.said_number("47", "mera lock four seven hai")
    assert not gates.said_number("47", "lock laga diya")
    assert not gates.said_number("7", "lock 7")  # one digit is too easy to hit by accident


def test_yes_and_no():
    for y in ("haan bana do", "Haan ji", "theek hai, kar do", "sari, podu", "ஆமா", "yes raise it", "हाँ"):
        assert gates.is_yes(y), y
    for n in ("nahi, ruko", "wait, part change karo", "illai", "वेंडाम", "no", "बिल्कुल नहीं", "haan... nahi ruko"):
        assert not gates.is_yes(n), n


def test_isolation_needs_lock_number_and_zero_energy():
    assert gates.confirms_isolation("47", "Lock number 47 laga diya, try start kiya, start nahi hua")[0]
    assert gates.confirms_isolation("47", "naalu ezhu lock pottachu, start aagala")[0]
    assert not gates.confirms_isolation("47", "try start kiya, start nahi hua")[0]  # no lock number
    assert not gates.confirms_isolation("47", "lock 47")[0]  # no isolation/zero energy words
    assert not gates.confirms_isolation("47", "")[0]


def test_sources_must_be_known_and_offered():
    assert gates.check_sources(["A"], {"A"}, {"A"})[0]
    assert not gates.check_sources([], {"A"}, {"A"})[0]
    assert not gates.check_sources(["B"], {"A"}, {"A", "B"})[0]
    assert not gates.check_sources(["A"], {"A"}, set())[0]


def test_read_back_needs_asset_number_spoken():
    assert gates.read_back_spoken("P-101 ke liye work order: coupling realign. Raise karun?", "P-101")
    assert gates.read_back_spoken("P one zero one ka work order bana raha hoon, theek hai?", "P-101")
    assert not gates.read_back_spoken("Work order ready hai, raise karun?", "P-101")


def test_uncited_detection():
    long = "Pehle bearing temperature check karo, phir coupling alignment dial gauge se dekho aur foundation bolts tight karo."
    assert gates.is_uncited_answer(long, [])
    assert not gates.is_uncited_answer(long, ["cite"])
    assert not gates.is_uncited_answer("Haan, boliye.", [])
    # an isolation reminder is never flagged, even without a tool in this exchange
    assert not gates.is_uncited_answer("Pehle pump ko isolate karna padega, MCC par lock-out kijiye aur lock number batayein.", [])


def test_quote_check_across_scripts():
    heard = "Coupling का spacer घिसा हुआ था और दो बोल्ट लूज़ थे।"
    assert gates.check_quote("Coupling ka spacer ghisa hua tha aur do bolt loose the", heard)[0]
    assert not gates.check_quote("The spacer element was worn and two bolts were loose", heard)[0]


def test_quote_check():
    heard = "Coupling ka spacer ghisa hua tha aur do bolt loose the, isliye vibration aa raha tha."
    assert gates.check_quote("Coupling ka spacer ghisa hua tha aur do bolt loose the", heard)[0]
    assert not gates.check_quote("The spacer element was worn and two bolts were loose", heard)[0]
