"""Official CELPIP-General test structure: the single source of truth for parts, timings and limits.

Timings follow the published CELPIP-General format. Listening per-question times are an
approximation (the real test times each question individually).
"""

WRITING_TASKS = {
    "w1": {
        "code": "w1",
        "name": "Task 1: Writing an Email",
        "minutes": 27,
        "min_words": 150,
        "max_words": 200,
        "description": "Write an email about an everyday situation, covering all three bullet points.",
    },
    "w2": {
        "code": "w2",
        "name": "Task 2: Responding to Survey Questions",
        "minutes": 26,
        "min_words": 150,
        "max_words": 200,
        "description": "Choose Option A or Option B in a survey and explain your choice.",
    },
}

SPEAKING_TASKS = {
    "s0": {"code": "s0", "name": "Practice Task", "prep": 30, "speak": 60, "image": False,
            "description": "Talk about a simple personal topic (not scored on the real test)."},
    "s1": {"code": "s1", "name": "Task 1: Giving Advice", "prep": 30, "speak": 90, "image": False,
            "description": "Give advice to someone about a situation they describe."},
    "s2": {"code": "s2", "name": "Task 2: Talking about a Personal Experience", "prep": 30, "speak": 60, "image": False,
            "description": "Describe a personal experience related to the prompt."},
    "s3": {"code": "s3", "name": "Task 3: Describing a Scene", "prep": 30, "speak": 60, "image": True,
            "description": "Describe a picture of a scene in as much detail as possible."},
    "s4": {"code": "s4", "name": "Task 4: Making Predictions", "prep": 30, "speak": 60, "image": True,
            "description": "Predict what will probably happen next in a scene."},
    "s5": {"code": "s5", "name": "Task 5: Comparing and Persuading", "choose": 60, "prep": 60, "speak": 60, "image": False,
            "description": "Choose one of two options, then persuade a family member that your choice is better than theirs."},
    "s6": {"code": "s6", "name": "Task 6: Dealing with a Difficult Situation", "prep": 60, "speak": 60, "image": False,
            "description": "Choose between two difficult options and explain your choice to one person."},
    "s7": {"code": "s7", "name": "Task 7: Expressing Opinions", "prep": 30, "speak": 90, "image": False,
            "description": "Give and support your opinion on a topic."},
    "s8": {"code": "s8", "name": "Task 8: Describing an Unusual Situation", "prep": 30, "speak": 60, "image": True,
            "description": "Describe an unusual object or situation to someone who cannot see it (e.g., on the phone)."},
}

READING_PARTS = {
    "r1": {"code": "r1", "name": "Part 1: Reading Correspondence", "questions": 11, "minutes": 11,
            "layout": "A personal letter or email (6 multiple-choice questions), then a reply with 5 inline blanks."},
    "r2": {"code": "r2", "name": "Part 2: Reading to Apply a Diagram", "questions": 8, "minutes": 9,
            "layout": "A diagram (table/schedule/plan) and an email about it with 5 inline blanks, then 3 multiple-choice questions."},
    "r3": {"code": "r3", "name": "Part 3: Reading for Information", "questions": 9, "minutes": 10,
            "layout": "An informational text in paragraphs A–D; for each statement choose the paragraph it belongs to, or E (not given)."},
    "r4": {"code": "r4", "name": "Part 4: Reading for Viewpoints", "questions": 10, "minutes": 13,
            "layout": "An article presenting viewpoints (5 multiple-choice questions), then a reader's comment with 5 inline blanks."},
}

LISTENING_PARTS = {
    "l1": {"code": "l1", "name": "Part 1: Listening to Problem Solving", "questions": 8, "segments": 3,
            "layout": "A conversation in three sections; questions after each section."},
    "l2": {"code": "l2", "name": "Part 2: Listening to a Daily Life Conversation", "questions": 5, "segments": 1,
            "layout": "One everyday conversation between two people."},
    "l3": {"code": "l3", "name": "Part 3: Listening for Information", "questions": 6, "segments": 1,
            "layout": "A conversation in which one person gives information to another."},
    "l4": {"code": "l4", "name": "Part 4: Listening to a News Item", "questions": 5, "segments": 1,
            "layout": "A single news report."},
    "l5": {"code": "l5", "name": "Part 5: Listening to a Discussion", "questions": 8, "segments": 1,
            "layout": "A discussion among three people (a video on the real test)."},
    "l6": {"code": "l6", "name": "Part 6: Listening for Viewpoints", "questions": 6, "segments": 1,
            "layout": "A report or talk presenting different viewpoints on an issue."},
}

LISTENING_SECONDS_PER_QUESTION = 45  # approximate

WRITING_DIMENSIONS = ["content_coherence", "vocabulary", "readability", "task_fulfillment"]
SPEAKING_DIMENSIONS = ["content_coherence", "vocabulary", "listenability", "task_fulfillment"]
DIMENSION_LABELS = {
    "content_coherence": "Content / Coherence",
    "vocabulary": "Vocabulary",
    "readability": "Readability",
    "listenability": "Listenability",
    "task_fulfillment": "Task Fulfillment",
}

SECTION_KINDS = {
    "writing": WRITING_TASKS,
    "speaking": SPEAKING_TASKS,
    "reading": READING_PARTS,
    "listening": LISTENING_PARTS,
}


def spec_for(kind: str) -> dict:
    for table in SECTION_KINDS.values():
        if kind in table:
            return table[kind]
    raise KeyError(kind)


def section_of(kind: str) -> str:
    for section, table in SECTION_KINDS.items():
        if kind in table:
            return section
    raise KeyError(kind)


def public_specs() -> dict:
    return {
        "writing": WRITING_TASKS,
        "speaking": SPEAKING_TASKS,
        "reading": READING_PARTS,
        "listening": LISTENING_PARTS,
        "listening_seconds_per_question": LISTENING_SECONDS_PER_QUESTION,
        "dimension_labels": DIMENSION_LABELS,
    }
