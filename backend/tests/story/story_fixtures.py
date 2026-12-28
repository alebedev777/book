from copy import deepcopy

CONCEPTS = {
    "candidates": [
        {
            "id": n,
            "premise": f"A different story {n}",
            "hero_want": "Deliver an invitation",
            "obstacle": "The lift is frightening",
            "stakes": "A friend is waiting",
            "turn": "An earlier decision helps",
            "ending": "The invitation arrives",
            "reader_hook": "Who will open?",
        }
        for n in range(1, 4)
    ]
}
SELECTION = {
    "selected_id": 2,
    "candidates": [
        {"id": n, "premise_ok": True, "ok": True, "reason": f"Specific reason {n}"} for n in range(1, 4)
    ],
}
SITUATION = {
    "hero_want": "Deliver an invitation",
    "obstacle": "The lift is frightening",
    "stakes": "A friend is waiting",
    "turn": "Ask a neighbour to ride together",
    "ending": "The invitation arrives",
    "characters": ["Маша: main child"],
    "places": [
        {"id": "hall", "name": "Площадка", "appearance": "Blue walls, grey lift doors"}
    ],
    "props": [
        {
            "id": "letter",
            "name": "Приглашение",
            "appearance": "A red folded paper envelope",
        }
    ],
    "moves": [
        {
            "action": f"Event {n}",
            "because": f"Cause {n}",
            "consequence": f"Consequence {n}",
        }
        for n in range(1, 5)
    ],
}
SPINE = {
    "title": "Красный конверт",
    "hero_name": "Маша",
    "pause_page": None,
    "pages": [
        {
            "page": n,
            "move": n,
            "action": f"Event {n}",
            "because": f"Cause {n}",
            "change": f"Change {n}",
            "illustration": f"Visual information {n}",
            "location_id": "hall",
            "prop_ids": ["letter"] if n < 4 else [],
            "prop_state": "folded",
            "names_on_page": ["Маша"],
            "speech": False,
        }
        for n in range(1, 5)
    ],
}
PROSE = {
    "title": "Красный конверт",
    "hero_name": "Маша",
    "pages": [
        {
            "page": 1,
            "text": "Маша спрятала приглашение за спиной. Интересно, кто откроет дверь?",
        },
        {"page": 2, "text": "Лифт загудел. Маша отступила, а сосед придержал дверь."},
        {"page": 3, "text": "«Можно вместе?» — спросила Маша. Они вошли в кабину."},
        {
            "page": 4,
            "text": "Дверь открылась. «Это мне?» Маша протянула красный конверт.",
        },
    ],
}
DESIGN = {
    "palette": ["blue", "red"],
    "light_by_page": ["daylight"] * 4,
    "cover_scene": "A child delivering an envelope in the blue hallway",
    "cover_camera": "Wide shot",
    "cover_in_frame": ["hero"],
    "pages": [
        {
            "page": n,
            "camera": "Wide shot",
            "scene": f"Moment {n}",
            "prop_state": "folded",
            "in_frame": ["hero"],
        }
        for n in range(1, 5)
    ],
}


def review(repair="none", criterion=None):
    data = {
        "premise_ok": True,
        "ok": repair == "none",
        "repair": repair,
        "book": "A concrete editorial diagnosis",
        "facts": [{"source": "Боится лифта", "page": 2, "quote": "Маша отступила"}],
        "sequence_editor": {
            "continuity": {"ok": True, "reason": "Specific page evidence"},
            "pacing": {"ok": True, "reason": "Specific page evidence"},
            "motivation": {"ok": True, "basis_page": 2, "scene_page": 3, "reason": "Испугалась и просит поехать вместе"},
            "setup": {"ok": True, "basis_page": 2, "scene_page": 3, "reason": "Сосед придержал дверь"},
            "emotional_payoff": {"ok": True, "basis_page": 1, "scene_page": 4, "reason": "Вопрос о приглашении получил ответ"},
        },
        "criteria": {
            name: {"ok": True, "reason": "Evidence from a specific scene"}
            for name in (
                "interest",
                "agency",
                "causality",
                "ending",
                "non_didactic",
                "brief_fidelity",
                "visual_consistency",
            )
        },
        "pages": [
            {"page": n, "ok": True, "problem": "", "fix": ""} for n in range(1, 5)
        ],
        "adult_note": "",
    }
    data["child_editor"] = deepcopy(data["criteria"])
    data["meaning_editor"] = {
        key: {"ok": True, "reason": "Specific page evidence"}
        for key in ("meaning_in_action", "emotional_safety", "parent_value", "age_fit", "conversation_potential")
    }
    if criterion:
        data["criteria"][criterion] = {"ok": False, "reason": "A specific defect"}
    if repair == "prose" and not criterion:
        data["pages"][0] = {
            "page": 1,
            "ok": False,
            "problem": "Awkward wording",
            "fix": "Shorten",
        }
    return deepcopy(data)
